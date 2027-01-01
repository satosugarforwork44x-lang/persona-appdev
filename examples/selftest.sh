#!/usr/bin/env bash
# 自己テスト：架空のアプリを作り、欠点を見つけ、直した版では鳴らず、甘いテストを見抜くことを確かめる。
set -euo pipefail
cd "$(dirname "$0")"
OUT=$(mktemp -d); trap 'rm -rf "$OUT"' EXIT
python3 make_demo.py "$OUT"
for a in bad good weak; do python3 ../scripts/scan_repo.py "$OUT/$a" --today 2027-01-01 -o "$OUT/$a.json"; done
python3 ../scripts/mutate_check.py "$OUT/good" mutations.example.json -o "$OUT/m-good.json"
python3 ../scripts/mutate_check.py "$OUT/weak" mutations.example.json -o "$OUT/m-weak.json"
python3 ../scripts/review.py profile.example.json "$OUT/bad.json" --facts facts.example.json --notes notes.example.json --json "$OUT/r.json" -o "$OUT/BAD.md"
python3 ../scripts/review.py profile.example.json "$OUT/weak.json" --mutate "$OUT/m-weak.json" --json "$OUT/w.json" -o "$OUT/WEAK.md"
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
(o / "p.json").write_text('{"scale": "huge"}')
assert subprocess.run([sys.executable, "../scripts/review.py", str(o / "p.json"), str(o / "bad.json"), "-o", str(o / "x.md")], capture_output=True).returncode
print("自己テスト ok：欠点25種を検出、直した版は0件、甘いテストを検出、試作では3件だけ")
PY
python3 ../scripts/gen_docs.py --check
python3 ../scripts/check_docs.py
python3 ../scripts/build_skill.py --check
