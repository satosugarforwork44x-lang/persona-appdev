#!/usr/bin/env python3
"""data/ から references/issues.md・roster.md・app_profile.md を作り直す。--check は食い違いの確認だけ。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
load = lambda n: json.loads((ROOT / "data" / n).read_text(encoding="utf-8"))
HOW = {"auto": "自動（scan_repo.py）", "hand": "手で確認（facts.json）", "mutate": "わざと壊す（mutate_check.py）"}
STANCE = {"target": "守る相手", "reviewer": "確かめる人", "guard": "悪用する人"}


def cond(rules: list[dict], spec: dict) -> str:
    def val(k, v):
        return spec[k]["ja"][spec[k]["values"].index(v)]
    return " または ".join("、かつ ".join(f"{spec[k]['q'].rstrip('か')}→{'・'.join(val(k, v) for v in vs)}" for k, vs in r.items()) for r in rules) or "いつも"


def docs() -> dict[str, str]:
    iss, ros, spec = load("issues.json"), load("roster.json"), load("profile.json")
    people = {c: [p["title"] for p in ros["personas"] if c in p["codes"]] for c in iss["issues"]}
    head = "<!-- data/ から scripts/gen_docs.py が作る。直接書き換えない -->\n\n"
    a = [head + "# 判定（D1〜D22）\n", iss["note"] + "\n", "出典の S1〜S5 は `bibliography.md`。\n", "| 判定 | 問題 | 重さ | 調べ方 | 対象 | 直し方 | 手間 | 合格しても示していないこと | 出典 |", "|---|---|---|---|---|---|---|---|---|"]
    a += [f"| {c} | {i['name']} | {i['severity']} | {HOW[i['how']]} | {cond(i['applies'], spec)} | {i['fix']} | {i['effort']} | {i['not_shown']} | {i['source']} |" for c, i in iss["issues"].items()]
    a += ["\n## 困る人\n", "| 判定 | 人物像 |", "|---|---|"] + [f"| {c} | {'、'.join(p)} |" for c, p in people.items()]
    b = [head + f"# 人物像（{len(ros['personas'])}種類）\n", ros["note"] + "\n"]
    for g, name in ros["groups"].items():
        b += [f"## {g} {name}\n", "| 番号 | 人物像 | 重み | 立場 | 気にすること | 見る判定 | 座る条件 |", "|---|---|---|---|---|---|---|"]
        b += [f"| {p['id']} | {p['title']} | {p['weight']} | {STANCE[p.get('stance', 'target')]} | {p['asks']} | {', '.join(p['codes'])} | {cond(p['applies'], spec)} |" for p in ros["personas"] if p["group"] == g]
        b.append("")
    c = [head + f"# 最初に聞く質問（{len(spec)}問）\n", "答えで、座る人物像と対象の判定が決まる。個人の小さなアプリに会社向けの基準を当てないための段階なので、飛ばさない。わからない項目は書かずに残す。報告に「答えると何人加わるか」が出る。platform は配列で複数書ける。\n", "| 項目 | 質問 | 答え |", "|---|---|---|"]
    c += [f"| `{k}` | {s['q']} | " + " / ".join(f"{j} `{json.dumps(v)}`" for j, v in zip(s["ja"], s["values"])) + " |" for k, s in spec.items()]
    return {"issues.md": "\n".join(a) + "\n", "roster.md": "\n".join(b).rstrip() + "\n", "app_profile.md": "\n".join(c) + "\n"}


def main() -> None:
    bad = []
    codes = set(load("issues.json")["issues"])
    for p in load("roster.json")["personas"]:
        bad += [f"{p['id']}: 知らない判定 {c}" for c in p["codes"] if c not in codes]
    seen = {c for p in load("roster.json")["personas"] for c in p["codes"]}
    bad += [f"{c}: 気にする人物像がいない" for c in codes - seen]
    for n, t in docs().items():
        f = ROOT / "references" / n
        if "--check" in sys.argv:
            if not f.exists() or f.read_text(encoding="utf-8") != t:
                bad.append(f"references/{n} が古い。scripts/gen_docs.py を実行する")
        else:
            f.write_text(t, encoding="utf-8")
    print("\n".join(bad) or "data と文書は一致")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
