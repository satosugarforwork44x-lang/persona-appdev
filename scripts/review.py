#!/usr/bin/env python3
"""事実に人物像を当て、直す順番をつけて報告する。

使い方:
    python3 scripts/review.py --questions                       # 最初に聞く質問
    python3 scripts/review.py profile.json scan.json -o REVIEW.md [--facts facts.json] [--mutate mutate.json] [--notes notes.json] [--json review.json]

profile.json  アプリの性格（data/profile.json の項目）。答えのない項目は「わからない」として報告する
facts.json    手で確かめたこと {"D12": {"hit": true, "evidence": "…", "not_shown": "…"}}。自動の結果より優先する
notes.json    予想・代わりに決めたこと・手での確かめ直し（references/verification.md）

点 = 問題の重さ × 困る人の重みの和。順番を決めるための見積もりで、測った値ではない。標準ライブラリだけで動く。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def load(p: Path | None) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p else {}


def aslist(x) -> list:
    return x if isinstance(x, list) else [x]


def applies(rules: list[dict], prof: dict) -> tuple[bool, set]:
    """(当てはまるか, 答えがなくて決められない項目)。答えのない項目は当てはめない。"""
    if not rules:
        return True, set()
    need: set = set()
    for r in rules:
        unknown = {k for k in r if prof.get(k) is None}
        known_ok = all(any(v in vals for v in aslist(prof[k])) for k, vals in r.items() if k not in unknown)
        if known_ok and not unknown:
            return True, set()
        if known_ok:
            need |= unknown
    return False, need


def check_profile(prof: dict, spec: dict) -> None:
    bad = [f"{k}: 知らない項目" for k in prof if k not in spec and not k.startswith("_")]
    for k, s in spec.items():
        if prof.get(k) is not None:
            bad += [f"{k}: {v!r} は使えない。使える値 {s['values']}" for v in aslist(prof[k]) if v not in s["values"]]
    if bad:
        raise SystemExit("profile の誤り：\n" + "\n".join(bad))


def esc(x) -> str:
    return str(x if x not in (None, "") else "—").replace("|", "\\|").replace("\n", " ")


def review(prof: dict, scan: dict, facts: dict, mutate: dict) -> dict:
    issues = load(DATA / "issues.json")["issues"]
    people = load(DATA / "roster.json")["personas"]
    unknown_codes = [c for c in facts if c not in issues]
    if unknown_codes:
        raise SystemExit(f"facts に知らない判定がある：{unknown_codes}")
    seated, need = [], {}
    for p in people:
        ok, q = applies(p["applies"], prof)
        if ok:
            seated.append(p)
        for k in q:
            need.setdefault(k, []).append(p["id"])
    out = {"hit": [], "pass": [], "unchecked": [], "na": [], "overruled": []}
    for c, i in issues.items():
        ok, q = applies(i["applies"], prof)
        if not ok:
            out["na"].append({"code": c, "why": f"未回答：{'、'.join(sorted(q))}" if q else "このアプリの条件では対象外"})
            continue
        auto = scan.get("facts", {}).get(c)
        r = dict(auto) if auto else {"status": "unchecked", "evidence": "手で確かめる" if i["how"] == "hand" else "まだ調べていない"}
        if c == "D3" and mutate:
            r = {"status": mutate["status"], "evidence": mutate["evidence"]}
        if c in facts:
            h = facts[c]
            if not isinstance(h.get("hit"), bool) or not h.get("evidence"):
                raise SystemExit(f"facts {c}: hit（true / false）と evidence が要る")
            new = "hit" if h["hit"] else "pass"
            if auto and auto["status"] in ("hit", "pass") and auto["status"] != new:
                out["overruled"].append(f"{c}：自動の結果（{auto['evidence']}）を、手の確認（{h['evidence']}）で置き換えた")
            r = {"status": new, "evidence": "手で確認：" + h["evidence"], "not_shown": h.get("not_shown")}
        hurt = [p for p in seated if c in p["codes"]]
        score = i["severity"] * sum(p["weight"] for p in hurt)
        out[r["status"]].append({"code": c, **{k: i[k] for k in ("name", "severity", "effort", "fix")}, "evidence": r["evidence"],
                                 "not_shown": r.get("not_shown") or i["not_shown"], "people": [p["id"] for p in hurt], "score": score})
    for k in ("hit", "unchecked"):
        out[k].sort(key=lambda x: (-x["score"], -x["severity"], x["code"]))
    out["seated"], out["need"] = seated, need
    out["left"] = [p["id"] for p in people if p not in seated]
    return out


def write(r: dict, prof: dict, scan: dict, notes: dict) -> str:
    title = {p["id"]: p["title"] for p in r["seated"]}
    names = {c: i["name"] for c, i in load(DATA / "issues.json")["issues"].items()}
    spec = load(DATA / "profile.json")
    L = [f"# アプリ開発の審査：{scan.get('root', '')}", "",
         f"見つかった問題 {len(r['hit'])}件、合格 {len(r['pass'])}件、**未確認 {len(r['unchecked'])}件**、対象外 {len(r['na'])}件。座った人物像は{len(r['seated'])}人。", "",
         "## 先に直す3つ", ""]
    for n, i in enumerate(r["hit"][:3], 1):
        who = "、".join(title[p] for p in i["people"][:3]) or "—"
        L += [f"{n}. **{i['name']}**（{i['code']}、手間：{i['effort']}）", f"   - 事実：{i['evidence']}", f"   - 困る人：{who}", f"   - 直し方：{i['fix']}"]
    if not r["hit"]:
        L.append("調べた範囲では見つからなかった。「問題がない」ではない。未確認の一覧を見る。")
    L += ["", "## 決めてほしいこと", ""]
    decs = notes.get("decisions", [])
    if decs:
        L += ["| 代わりに決めたこと | ほかの選び方 | 違っていたら | 同意 |", "|---|---|---|---|"]
        L += [f"| {esc(d.get('what'))} | {esc(d.get('instead_of'))} | {esc(d.get('if_wrong'))} | {'済み' if d.get('confirmed') is True else '**未確認**'} |" for d in decs]
    for k, ids in sorted(r["need"].items()):
        L.append(f"- 未回答の質問「{spec[k]['q']}」：答えると、{len(ids)}人が加わるかもしれない")
    L += [f"- {x}" for x in r["overruled"]]
    if not decs and not r["need"] and not r["overruled"]:
        L.append("- 記録なし。審査では必ず何かを代わりに決めている。notes.json に書く")
    L += ["", "## 見つかった問題（点の高い順）", "", "| 判定 | 問題 | 点 | 重さ | 困る人 | 事実 | 直し方 | 手間 |", "|---|---|---|---|---|---|---|---|"]
    L += [f"| {i['code']} | {i['name']} | {i['score']} | {i['severity']} | {esc('、'.join(title[p] for p in i['people']))} | {esc(i['evidence'])} | {esc(i['fix'])} | {i['effort']} |" for i in r["hit"]] or ["| — | なし | | | | | | |"]
    L += ["", "## 未確認（問題なしではない）", ""] + ([f"- **{i['code']} {i['name']}**：{i['evidence']}" for i in r["unchecked"]] or ["- なし"])
    L += ["", "## 合格と、合格が示していないこと", "", "| 判定 | なかった問題 | わかったこと | 示していないこと |", "|---|---|---|---|"]
    L += [f"| {i['code']} | {i['name']} | {esc(i['evidence'])} | {esc(i['not_shown'])} |" for i in r["pass"]] or ["| — | なし | | |"]
    L += ["", "## 予想と結果", ""]
    preds = notes.get("predictions", [])
    if preds:
        where = {i["code"]: s for s, t in (("hit", "見つかった"), ("pass", "なかった"), ("unchecked", "**未確認**")) for i in r[s]}
        label = {"hit": "見つかった", "pass": "なかった", "unchecked": "**未確認**"}
        L += ["| 予想した問題 | 予想した人 | 理由 | 結果 |", "|---|---|---|---|"]
        for p in preds:
            if p.get("code") not in names:
                raise SystemExit(f"notes の予想に知らない判定がある：{p.get('code')}")
            L.append(f"| {p['code']} {names[p['code']]} | {esc(p.get('by'))} | {esc(p.get('why'))} | {label.get(where.get(p['code']), '対象外')} |")
        miss = [i["code"] + " " + i["name"] for i in r["hit"] if i["code"] not in {p["code"] for p in preds}]
        L += ["", "予想していなかった問題：" + ("、".join(miss) or "なし")]
    else:
        L.append("記録なし。測る前の予想がないと、この結果への「やっぱり」は当てにならない。")
    L += ["", "## 手での確かめ直し", ""]
    sp = notes.get("spot_checks", [])
    if sp:
        L += ["| 主張 | 確かめ方 | 見えたもの | 一致 |", "|---|---|---|---|"]
        L += [f"| {esc(s.get('claim'))} | {esc(s.get('how'))} | {esc(s.get('seen'))} | {'はい' if s.get('agrees') is True else '**いいえ**' if s.get('agrees') is False else '**未実施**'} |" for s in sp]
    else:
        L.append("記録なし。合格した項目も1つ含めて、3件以上を手で確かめる。")
    L += ["", "## 座った人物像", "", "| 人物像 | 重み | 気にすること |", "|---|---|---|"]
    L += [f"| {p['title']} | {p['weight']} | {p['asks']} |" for p in r["seated"]]
    L += ["", f"座らなかった人物像：{len(r['left'])}人。対象外の判定：" + ("、".join(f"{x['code']}（{x['why']}）" for x in r["na"]) or "なし"),
          "", "## 仮定と限界", "",
          "- 点は「重さ × 困る人の重みの和」。重さ、重み、基準値" + (f"（{'、'.join(f'{k}={v}' for k, v in scan['limits'].items())}）" if scan.get("limits") else "") + "は仮定で、順番の目安にしか使えない。",
          "- 人物像は原型で、実際の利用者や専門家の代わりではない。",
          "- 自動の検査は決まった書き方だけを探す。見つからないことは、ないことの証明ではない。",
          "- 安全や法律の最終判断は、専門の道具と専門家で確かめる。"]
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("profile", type=Path, nargs="?")
    ap.add_argument("scan", type=Path, nargs="?")
    ap.add_argument("--facts", type=Path)
    ap.add_argument("--mutate", type=Path)
    ap.add_argument("--notes", type=Path)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--questions", action="store_true")
    ap.add_argument("-o", "--out", type=Path, default=Path("REVIEW.md"))
    a = ap.parse_args()
    spec = load(DATA / "profile.json")
    if a.questions:
        for k, s in spec.items():
            print(f"{s['q']}  [{k}]\n    " + " / ".join(f"{j}={json.dumps(v)}" for j, v in zip(s["ja"], s["values"])))
        return
    if not a.profile or not a.scan:
        ap.error("profile.json と scan.json が要る（質問は --questions）")
    prof, scan, notes = load(a.profile), load(a.scan), load(a.notes)
    check_profile(prof, spec)
    r = review(prof, scan, load(a.facts), load(a.mutate))
    a.out.write_text(write(r, prof, scan, notes), encoding="utf-8")
    if a.json:
        a.json.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"問題{len(r['hit'])}、合格{len(r['pass'])}、未確認{len(r['unchecked'])}、対象外{len(r['na'])}、人物像{len(r['seated'])} -> {a.out}")


if __name__ == "__main__":
    main()
