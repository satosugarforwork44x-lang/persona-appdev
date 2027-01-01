#!/usr/bin/env python3
"""data/ から references/issues.md・roster.md・app_profile.md を作り直す。--check は食い違いの確認だけ。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
load = lambda n: json.loads((ROOT / "data" / n).read_text(encoding="utf-8"))
HOW = {"auto": "自動（scan_repo.py）", "hand": "手で確認（facts.json）", "mutate": "わざと壊す（mutate_check.py）"}
STANCE = {"target": "守る相手", "reviewer": "確かめる人", "guard": "悪用する人", "persuade": "説明が要る人"}


def cond(rules: list[dict], spec: dict) -> str:
    def val(k, v):
        return spec[k]["ja"][spec[k]["values"].index(v)]
    return " または ".join("、かつ ".join(f"{spec[k]['q'].rstrip('か')}→{'・'.join(val(k, v) for v in vs)}" for k, vs in r.items()) for r in rules) or "いつも"


def docs() -> dict[str, str]:
    iss, ros, spec = load("issues.json"), load("roster.json"), load("profile.json")
    people = {c: [p["title"] for p in ros["personas"] if c in p["codes"]] for c in iss["issues"]}
    head = "<!-- data/ から scripts/gen_docs.py が作る。直接書き換えない -->\n\n"
    a = [head + f"# 判定（D1〜D{len(iss['issues'])}）\n", iss["note"] + "\n", "出典の S1〜S12 は `bibliography.md`。\n"]
    for s, t in iss["stages"].items():
        a += [f"## {s}（{t}）\n"]
        for c, i in iss["issues"].items():
            if i["stage"] == s:
                a += [f"### {c} {i['name']}\n", f"- {'公開を止める。' if i.get('stop') else ''}重さ {i['severity']}、手間：{i['effort']}、調べ方：{HOW[i['how']]}"]
                a += [f"- 見る所：{i['look']}"] if i.get("look") else []
                a += [f"- 対象：{cond(i['applies'], spec)}", f"- 直し方：{i['fix']}", f"- 合格しても示していないこと：{i['not_shown']}", f"- 困る人：{'、'.join(people[c])}", f"- 放っておくと：{i['trouble']}", f"- 出典：{i['source']}\n"]
    b = [head + f"# 人物像（{len(ros['personas'])}種類）\n", ros["note"] + "\n"]
    for g, name in ros["groups"].items():
        b += [f"## {g} {name}\n"]
        for p in ros["personas"]:
            if p["group"] == g:
                b += [f"### {p['id']} {p['title']}\n", f"- 重み {p['weight']}、{STANCE[p['stance']]}、習熟：{p['level']}", f"- 場面：{p['scene']}", f"- 聞くこと：{p['asks']}", f"- 納得する証拠：{p['proof']}",
                      f"- 見落としがちなこと：{p['blind']}", f"- 見る判定：{', '.join(p['codes'])}", f"- 座る条件：{cond(p['applies'], spec)}\n"]
    c = [head + f"# 最初に聞く質問（{len(spec)}問）\n", "答えで、座る人物像と対象の判定が決まる。個人の小さなアプリに会社向けの基準を当てないための段階なので、飛ばさない。わからない項目は書かずに残す。報告に「答えると何人加わるか」が出る。platform は配列で複数書ける。\n", "| 項目 | 質問 | 答え |", "|---|---|---|"]
    c += [f"| `{k}` | {s['q']} | " + " / ".join(f"{j} `{json.dumps(v)}`" for j, v in zip(s["ja"], s["values"])) + " |" for k, s in spec.items()]
    con = load("concept.json")
    e = [head + "# 構想のときの問い\n", con["note"] + "\n", "## 構想の芯\n"] + [f"- {t}（`{k}`）" for k, t in con["core"].items()] + ["\n## 作る前の問い\n"]
    e += [f"- **{q['q']}**（{q['code']}・{q['kind']}）後からだと：{q['later']}。考え方：{q['hint']}。対象：{cond(q['applies'], spec)}" for q in con["questions"]]
    return {"concept.md": "\n".join(e) + "\n", "issues.md": "\n".join(a) + "\n", "roster.md": "\n".join(b).rstrip() + "\n", "app_profile.md": "\n".join(c) + "\n"}


def main() -> None:
    bad = []
    codes = set(load("issues.json")["issues"])
    for p in load("roster.json")["personas"]:
        bad += [f"{p['id']}: 知らない判定 {c}" for c in p["codes"] if c not in codes]
    bad += [f"構想の問い {q['code']}: 知らない判定" for q in load("concept.json")["questions"] if q["code"] not in codes]
    seen = {c for p in load("roster.json")["personas"] for c in p["codes"]}
    bad += [f"{c}: 気にする人物像がいない" for c in codes - seen]
    # 人物像の質：同じ目の人を2人置かない。どの段階にも、困る人と確かめる人がいる。
    iss, ps = load("issues.json"), load("roster.json")["personas"]
    for n, p in enumerate(ps):
        bad += [f"{p['id']}: {k} が空" for k in ("scene", "asks", "proof", "blind", "level", "stance", "codes") if not p.get(k)]
        for q in ps[n + 1:]:
            x, y = set(p["codes"]), set(q["codes"])
            if len(x & y) / len(x | y) > 0.6:
                bad.append(f"{p['id']} と {q['id']}: 見る判定がほとんど同じ（{len(x & y)}/{len(x | y)}）")
    for s in iss["stages"]:
        cs = {c for c, i in iss["issues"].items() if i["stage"] == s}
        who = [p for p in ps if cs & set(p["codes"])]
        if len(cs) < 3 or len(who) < 4 or len({p["stance"] for p in who}) < 2:
            bad.append(f"段階「{s}」が薄い：判定{len(cs)}、人物像{len(who)}")
    bad += [f"{c}: 最初に困る人（{i['lead']}）が、この判定を見ていない" for c, i in iss["issues"].items() if c not in next(p["codes"] for p in ps if p["id"] == i["lead"])]
    bad += [f"{c}: 手で確かめる手順（look）がない" for c, i in iss["issues"].items() if i["how"] == "hand" and not i.get("look")]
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
