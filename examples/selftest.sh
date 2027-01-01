#!/usr/bin/env bash
# 自己テスト：架空のアプリを作り、欠点を見つけ、直した版では鳴らず、甘いテストを見抜くことを確かめる。
set -euo pipefail
cd "$(dirname "$0")"
OUT=$(mktemp -d); trap 'rm -rf "$OUT"' EXIT
python3 make_demo.py "$OUT"
for a in bad good weak; do python3 ../scripts/scan_repo.py "$OUT/$a" --today 2027-01-01 -o "$OUT/$a.json"; done
for a in ios android desktop; do for k in bad good; do python3 ../scripts/scan_repo.py "$OUT/${a}_$k" --today 2027-01-01 -o "$OUT/${a}_$k.json" >/dev/null; done; done
for a in cream purple plain; do python3 ../scripts/scan_repo.py "$OUT/$a" --today 2027-01-01 -o "$OUT/$a.json" >/dev/null; done
python3 ../scripts/review.py profile.example.json "$OUT/bad.json" --only design -o "$OUT/ONLY.md"
python3 ../scripts/mutate_check.py "$OUT/good" mutations.example.json -o "$OUT/m-good.json"
python3 ../scripts/mutate_check.py "$OUT/weak" mutations.example.json -o "$OUT/m-weak.json"
python3 ../scripts/review.py profile.example.json "$OUT/bad.json" --facts facts.example.json --notes notes.example.json --json "$OUT/r.json" -o "$OUT/BAD.md"
python3 ../scripts/review.py profile.example.json "$OUT/weak.json" --mutate "$OUT/m-weak.json" --json "$OUT/w.json" -o "$OUT/WEAK.md"
# 段階の分かれ道：構想・作りかけ・完成
echo '{"stage": "idea", "platform": ["mobile"], "os": ["android"], "exposure": "public", "stores_data": "device", "accounts": false}' > "$OUT/idea.p.json"
python3 ../scripts/plan.py "$OUT/idea.p.json" idea.example.json -o "$OUT/PLAN.md"
python3 -c "import json,sys; p=json.load(open('profile.example.json')); p['stage']='building'; json.dump(p, open(sys.argv[1],'w'))" "$OUT/building.p.json"
python3 ../scripts/review.py "$OUT/building.p.json" "$OUT/bad.json" --idea idea.example.json --json "$OUT/b.json" -o "$OUT/BUILD.md"
echo '{"lifetime": "throwaway", "scale": "solo", "exposure": "private", "platform": ["cli"]}' > "$OUT/tiny.json"
python3 ../scripts/review.py "$OUT/tiny.json" "$OUT/bad.json" --json "$OUT/t.json" -o "$OUT/TINY.md"
OUT="$OUT" python3 - <<'PY'
import json, os
from pathlib import Path
o = Path(os.environ["OUT"])
j = lambda n: json.loads((o / n).read_text(encoding="utf-8"))
hits = lambda n: {c for c, v in j(n)["facts"].items() if v["status"] == "hit"}
want = {"D1", "D2", "D6", "D7", "D8", "D10", "D11", "D13", "D15", "D16", "D17", "D20", "D22",
        "D24", "D25", "D26", "D27", "D29", "D32", "D35", "D36", "D38", "D40", "D42", "D45"}
assert hits("bad.json") == want, ("bad", hits("bad.json") ^ want)
assert hits("good.json") == set(), ("good で誤って鳴った", hits("good.json"))
assert "AKIAABCD" not in (o / "bad.json").read_text() + (o / "BAD.md").read_text(), "鍵の値が報告に出ている"
# スマホとデスクトップ：欠点では鳴り、直した版では鳴らない
for app, codes_ in {"ios": {"D47"}, "android": {"D7", "D47"}, "desktop": {"D49", "D50"}}.items():
    b, g = (j(f"{app}_{k}.json")["facts"] for k in ("bad", "good"))
    for c in codes_:
        assert b[c]["status"] == "hit" and g[c]["status"] == "pass", (app, c, b[c], g[c])
# 構想では合否を出さず、わからないことを残し、否定されたこと（ログイン）は聞かない
plan, build = (o / "PLAN.md").read_text(encoding="utf-8"), (o / "BUILD.md").read_text(encoding="utf-8")
assert "ログイン" not in plan and "AI が間違えたら" not in plan and "アプリの中で AI を呼びますか" in plan and plan.count("12人いるか") == 1 and "12人" in plan and "やめるか作り直すか" in plan and "脆弱性" not in plan and len(plan) < 2500, len(plan)
b = j("b.json")
assert {"D7", "D16", "D1"} <= {i["code"] for i in b["hit"]} and {"D11", "D42", "D20"} <= {i["code"] for i in b["later"]}, "作りかけの絞り込み"
assert "構想で決めたことと、今の実物" in build and j("r.json")["later"] == []
# 公開を止めるものが先に来る
order = [i["code"] for i in j("r.json")["hit"]]
assert order.index("D2") > max(order.index("D1"), order.index("D45")), "テストを作る前に、自動化を勧めている"
assert j("r.json")["hit"][0]["stop"], "公開を止める問題が1番目に来ていない"
# 見た目・導線・名前：2つの型で鳴り、虹色の部品では鳴らない。だれが作ったかは言わない
c, u, n = (j(f"{k}.json")["facts"] for k in ("cream", "purple", "plain"))
assert all(c[k]["status"] == "hit" for k in ("D55", "D59", "D63", "D64")) and "Claude 型" in c["D55"]["evidence"], {k: c[k] for k in ("D55", "D59", "D63", "D64")}
assert u["D55"]["status"] == "hit" and "グラデーション型" in u["D55"]["evidence"] and "Claude 型" not in u["D55"]["evidence"], u["D55"]
assert all(n[k]["status"] == "pass" for k in ("D55", "D56", "D59", "D63", "D64")), {k: n[k] for k in ("D55", "D56", "D59", "D63", "D64")}
only = (o / "ONLY.md").read_text(encoding="utf-8")
assert "だけを見た報告" in only and "公開を止めるものが" in only and "### 公開" not in only and "### 見た目と名前" in only
assert j("m-good.json")["status"] == "pass" and j("m-weak.json")["status"] == "hit"
assert not any(m["noticed"] for m in j("m-weak.json")["mutations"])
r, w, t = j("r.json"), j("w.json"), j("t.json")
codes = lambda x, k: {i["code"] for i in x[k]}
assert {"D12"} <= codes(r, "hit") and {"D19"} <= codes(r, "pass") and {"D4", "D14", "D18", "D21", "D23", "D28", "D30", "D31", "D39"} <= codes(r, "unchecked")
assert "portfolio" in r["need"], "未回答の質問が報告されない"
assert "D3" in codes(w, "hit")
assert all(i["people"] for i in r["hit"]), ("困る人がいない問題", [i["code"] for i in r["hit"] if not i["people"]])
assert codes(t, "hit") == {"D7", "D16", "D40"}, ("使い捨ての試作に多すぎる指摘", codes(t, "hit"))
# スマホで読める表か（4列まで）、根拠の強さと作り方が書かれているか
md = (o / "BAD.md").read_text(encoding="utf-8")
assert len(md) < 6000, ("最初に読む報告が長すぎる", len(md))
md += (o / "BAD_detail.md").read_text(encoding="utf-8")
assert max((l.count("|") - 1 for l in md.splitlines() if l.startswith("|")), default=0) <= 4, "表が広すぎる"
assert "事実（自動）" in md and "事実（手で確認）" in md and "測った日 2027-01-01" in md
# 直さないと決めたものは、期限まで順番から外れ、期限が過ぎたら戻る
assert "D32" in codes(r, "accepted") and "D42" in codes(r, "hit"), codes(r, "accepted")
import subprocess, sys
assert subprocess.run([sys.executable, "../scripts/review.py", str(o / "idea.p.json"), str(o / "bad.json"), "-o", str(o / "x.md")], capture_output=True).returncode, "構想なのに測ってしまう"
(o / "p.json").write_text('{"scale": "huge"}')
assert subprocess.run([sys.executable, "../scripts/review.py", str(o / "p.json"), str(o / "bad.json"), "-o", str(o / "x.md")], capture_output=True).returncode
# 英語だけの画面でも、言葉の混在と、中身のわからないボタンを見つける
for name, labels, want_ in (("en_mixed", ["Log in", "Sign in", "Learn more", "Submit"], "hit"), ("en_clean", ["Log in", "Send quote", "Settings"], "pass")):
    (o / name).mkdir()
    (o / name / "index.html").write_text('<html lang="en"><title>Demo</title>' + "".join(f"<button>{x}</button>" for x in labels) + "</html>")
    subprocess.run([sys.executable, "../scripts/scan_repo.py", str(o / name), "--lang", "en", "-o", str(o / f"{name}.json")], check=True, capture_output=True)
    f = j(f"{name}.json")["facts"]
    assert f["D63"]["status"] == f["D64"]["status"] == want_, (name, f["D63"], f["D64"])
print("自己テスト ok：欠点25種を検出、直した版は0件、甘いテストを検出、試作では3件だけ")
PY
python3 check_lang.py "$OUT"
python3 ../scripts/gen_docs.py --check
python3 ../scripts/check_docs.py
python3 ../scripts/build_skill.py --check
