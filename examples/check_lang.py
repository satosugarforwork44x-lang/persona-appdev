#!/usr/bin/env python3
"""--lang en / de の報告に日本語が残らないことと、判定の結果が日本語版と同じことを確かめる（selftest.sh から呼ぶ）。

使い方: python3 examples/check_lang.py <自己テストの作業フォルダ>
"""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scripts"))
from lang import DATA, JA, Lang  # noqa: E402

bad: list[str] = []
load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))


def literals(path: Path, only: set | None = None) -> list[str]:
    """コードの中の日本語の文。埋め込みの値は 7 にする。文書の説明と argparse の help は除く。"""
    tree, out, skip = ast.parse(path.read_text(encoding="utf-8")), [], set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            skip.add(n.value)
        if isinstance(n, ast.keyword) and n.arg == "help" or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in {"SYNONYMS", "VAGUE", "VAGUE_LABEL", "said"}:
            skip |= set(ast.walk(n))
        if isinstance(n, ast.Call) and getattr(getattr(n.func, "value", None), "id", "") == "re":
            skip |= set(ast.walk(n))
        if isinstance(n, ast.JoinedStr):
            skip |= {v for v in n.values if isinstance(v, ast.Constant)}
    for n in ast.walk(tree):
        if n in skip:
            continue
        if isinstance(n, ast.JoinedStr):
            out.append("".join(v.value if isinstance(v, ast.Constant) else "7" for v in n.values))
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            out.append(n.value)
    return [s for s in out if JA.search(s)]


# つなげて初めて文になる部品（つなげた形は下の SAMPLES で確かめる）
PARTS = {"は終了済み", "は残り7日", "のに、package.json には 7 と書いてある", "なし", "あり", "、設計の説明は", "README 以外に見つからない", "7件（7）",
         "変更した人は（AI を除いて）7人7、設計の説明は", "7件の変更7のうち7件（7）は、件名だけで理由がわからない", "変更履歴 7、タグ 7件", "と", "「7」（7）", "ない", "生成り", "ほか7件"}
SAMPLES = ["node 18（.nvmrc、期限 2025-04-30）は終了済み", "node 22（a、期限 2027-04-30）は残り119日。期限の表は 2027-01-01 時点", "LICENSE ファイルがないのに、package.json には MIT と書いてある",
           "変更した人は（AI を除いて）2人（履歴の一部だけ）、設計の説明は3件（a.md、b.md）", "変更した人は（AI を除いて）1人、設計の説明はREADME 以外に見つからない",
           "12件の変更（履歴の一部だけ）のうち5件（42%）は、件名だけで理由がわからない。例：fix", "12件の変更のうち5件（42%）は、件名だけで理由がわからない",
           "変更履歴 なし、タグ 0件、package.json の版 1.0.0", "変更履歴 CHANGELOG.md、タグ 2件", "a.js、b.js ほか3件", "似た言葉が混ざっている：「保存」（a.html:1）と「セーブ」（b.html:2）"]

for code in ("en", "de"):
    t = Lang(code)
    for name, key in (("issues.json", "issues"), ("profile.json", "questions")):
        have = load(DATA / name)
        have = have.get("issues", have)
        if set(have) != set(t.t[key]):
            bad.append(f"{code} {key}: {sorted(set(have) ^ set(t.t[key]))} が片方にしかない")
    for k, i in load(DATA / "issues.json")["issues"].items():
        bad += [f"{code} {k}.{f}: 訳がない" for f in ("name", "trouble", "fix", "look", "not_shown") if i.get(f) and not t.t["issues"].get(k, {}).get(f)]
    for p in load(DATA / "roster.json")["personas"]:
        bad += [f"{code} {p['id']}.{f}: 訳がない" for f in ("title", "scene", "asks", "proof", "blind") if p.get(f) and not t.t["people"].get(p["id"], {}).get(f)]
    for k, q in load(DATA / "profile.json").items():
        if len(q["values"]) != len(t.t["questions"][k]["ja"]):
            bad.append(f"{code} 質問 {k}: 選ぶ答えの数が違う")
    c = load(DATA / "concept.json")
    if {q["code"] for q in c["questions"]} != set(t.t["concept"]) or set(c["core"]) != set(t.t["core"]):
        bad.append(f"{code} 構想の問いがそろっていない")
    body = json.dumps({k: v for k, v in t.t.items() if k not in ("frame", "evidence")}, ensure_ascii=False) + "".join(b for k in ("frame", "evidence") for _, b in t.t[k])
    bad += [f"{code} の訳に日本語が残る：{m.group(0)}" for m in JA.finditer(body)]
    for a, b in t.t["frame"] + t.t["evidence"]:
        if {int(x) for x in re.findall(r"\\(\d)", b)} != set(range(1, len(re.findall(r"<[nxd]>", a)) + 1)):
            bad.append(f"{code} 埋め込みの数が違う：{a}")
    for s in [x for f in ("scan_repo.py", "mutate_check.py") for x in literals(ROOT / "scripts" / f)] + SAMPLES:
        got = re.sub(r'"[^"]*"', "", t.fill(t.evidence(s)))
        if s not in PARTS and JA.search(got) and JA.search(t.out(s)):
            bad.append(f"{code} 自動の結果の訳がない：{s} -> {got}")

if len(sys.argv) > 1:  # 架空のアプリで、報告を実際に出す
    o = Path(sys.argv[1])
    run = lambda *a: subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True, cwd=HERE, check=True).stdout
    ex = {"facts": HERE / "facts.example.json", "notes": HERE / "notes.example.json", "idea": HERE / "idea.example.json", "broken": HERE / "mutations.example.json"}
    mine = sorted({s for f in ex.values() for s in re.findall(r'"([^"\n]*)"', f.read_text(encoding="utf-8")) if JA.search(s)}, key=len, reverse=True)  # 利用者が書いた文は訳さない
    for code in ("en", "de"):
        scans = [p for p in sorted(o.glob("*.json")) if "facts" in load(p)]
        for p in scans:
            for prof in (HERE / "profile.example.json", o / "building.p.json", o / "tiny.json"):
                args = [ROOT / "scripts/review.py", prof, p, "--facts", ex["facts"], "--notes", ex["notes"], "--idea", ex["idea"], "--mutate", o / "m-weak.json"]
                said = run(*args, "--lang", code, "--json", o / "l.json", "-o", o / "L.md")
                run(*args, "--json", o / "j.json", "-o", o / "J.md")
                a, b = load(o / "l.json"), load(o / "j.json")
                if any([x["code"] for x in a[k]] != [x["code"] for x in b[k]] for k in ("hit", "pass", "unchecked", "na", "accepted", "later")):
                    bad.append(f"{code} {p.name}: 日本語版と結果か順番が違う")
                for text in (said, (o / "L.md").read_text(encoding="utf-8"), (o / "L_detail.md").read_text(encoding="utf-8")):
                    for m in mine:
                        text = text.replace(m.rstrip("。"), "")
                    for line in text.splitlines():
                        if JA.search(re.sub(r'"[^"]*"', "", line)) or "\ue000" in line:
                            bad.append(f"{code} {p.name} {prof.name}: {line[:200]}")
        plan = run(ROOT / "scripts/plan.py", o / "idea.p.json", ex["idea"], "--lang", code, "-o", o / "P.md") + (o / "P.md").read_text(encoding="utf-8") + run(ROOT / "scripts/review.py", "--questions", "--lang", code)
        for m in mine:
            plan = plan.replace(m, "")
        bad += [f"{code} 構想：{x[:200]}" for x in plan.splitlines() if JA.search(x)]

print("\n".join(dict.fromkeys(bad)) or "訳は ok：英語とドイツ語の報告に日本語が残らず、結果は日本語版と同じ")
sys.exit(bool(bad))
