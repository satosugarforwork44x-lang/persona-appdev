#!/usr/bin/env python3
"""事実に人物像を当て、直す順番をつけて報告する。

使い方:
    python3 scripts/review.py --questions [--lang en|de]        # 最初に聞く質問
    python3 scripts/review.py profile.json scan.json -o REVIEW.md [--facts facts.json] [--mutate mutate.json] [--notes notes.json] [--json review.json] [--lang en|de]

profile.json  アプリの性格（data/profile.json の項目）。答えのない項目は「わからない」として報告する
facts.json    手で確かめたこと {"D12": {"hit": true, "evidence": "…", "not_shown": "…"}}。自動の結果より優先する
notes.json    予想・代わりに決めたこと・手での確かめ直し・直さないと決めたこと（references/verification.md）

点 = 問題の重さ × 困る人の重みの和。順番を決めるための見積もりで、測った値ではない。標準ライブラリだけで動く。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import lang

VERSION = "0.6.0"
DATA = Path(__file__).resolve().parent.parent / "data"


def load(p: Path | None) -> dict:
    d = json.loads(p.read_text(encoding="utf-8")) if p else {}
    return lang.L.data(p.name, d) if p and p.parent == DATA else d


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
    return str(x if x not in (None, "") else "—").replace("\n", " ").rstrip("。")


def split_later(out: dict) -> None:
    """作りかけのときは、止めるもの・待つもの・後から変えにくいもの・中心のテストだけを今のこととし、残りは公開前に回す。"""
    now = {q["code"] for q in load(DATA / "concept.json")["questions"]} | {"D45"}
    for k in ("hit", "unchecked"):
        out["later"] += [i for i in out[k] if not (i["stop"] or i["early"] or i["code"] in now)]
        out[k] = [i for i in out[k] if i not in out["later"]]


def sturdy(hits: list[dict], seated: list[dict]) -> None:
    """重みは仮定なので、別の数え方でも上位に残るかを調べる（4通り中いくつで上位5件に入るか）。"""
    w = {p["id"]: p["weight"] for p in seated}
    ways = [lambda i: i["score"], lambda i: i["severity"] * len(i["people"]),
            lambda i: i["severity"] * max((w[p] for p in i["people"]), default=0), lambda i: i["severity"]]
    for i in hits:
        i["ways"] = 0
    for f in ways:
        cut = sorted((f(i) for i in hits), reverse=True)[:5]
        for i in hits:
            i["ways"] += bool(cut) and f(i) >= cut[-1]


def review(prof: dict, scan: dict, facts: dict, mutate: dict, notes: dict | None = None, today: str | None = None) -> dict:
    issues = load(DATA / "issues.json")["issues"]
    people = load(DATA / "roster.json")["personas"]
    notes = notes or {}
    bad = [c for c in [*facts, *(a.get("code") for a in notes.get("accepted", []))] if c not in issues]
    if bad:
        raise SystemExit(f"知らない判定がある：{bad}")
    seated, need = [], {}
    for p in people:
        ok, q = applies(p["applies"], prof)
        if ok:
            seated.append(p)
        for k in q:
            need.setdefault(k, []).append(p["id"])
    out = {"hit": [], "pass": [], "unchecked": [], "na": [], "overruled": [], "accepted": [], "later": []}
    keep = {a["code"]: a for a in notes.get("accepted", []) if a.get("why") and a.get("until") and a["until"] >= (today or dt.date.today().isoformat())}
    for c, i in issues.items():
        ok, q = applies(i["applies"], prof)
        if not ok:
            out["na"].append({"code": c, "name": i["name"], "why": f"未回答：{'、'.join(sorted(q))}" if q else "このアプリの条件では対象外"})
            continue
        auto = scan.get("facts", {}).get(c)
        r = dict(auto) if auto else {"status": "unchecked", "evidence": ""}
        basis = "自動"
        if c == "D3" and mutate:
            r, basis = {"status": mutate["status"], "evidence": mutate["evidence"]}, "壊して確認"
        if c == "D3" and not mutate and scan.get("test_files") == 0:
            r = {"status": "na", "evidence": "テストがない。先に D1 を直す"}
        if c in facts:
            h = facts[c]
            if not isinstance(h.get("hit"), bool) or not h.get("evidence"):
                raise SystemExit(f"facts {c}: hit（true / false）と evidence が要る")
            new = "hit" if h["hit"] else "pass"
            if auto and auto["status"] in ("hit", "pass") and auto["status"] != new:
                out["overruled"].append(f"{c} {i['name']}：自動の結果（{auto['evidence']}）を、手の確認（{h['evidence']}）で置き換えた")
            r, basis = {"status": new, "evidence": h["evidence"], "not_shown": h.get("not_shown")}, "手で確認"
        if r["status"] == "na":
            out["na"].append({"code": c, "name": i["name"], "why": r["evidence"]})
            continue
        hurt = [p for p in seated if c in p["codes"]]
        row = {"code": c, **{k: i[k] for k in ("stage", "name", "severity", "effort", "fix", "lead", "trouble")}, "stop": bool(i.get("stop")), "early": bool(i.get("early")), "hand": i["how"] == "hand", "evidence": r["evidence"], "basis": basis,
               "look": i.get("look") or {"mutate": "テストがあれば mutate_check.py で壊してみる"}.get(i["how"], ""),
               "not_shown": r.get("not_shown") or i["not_shown"], "people": [p["id"] for p in hurt], "score": i["severity"] * sum(p["weight"] for p in hurt)}
        if r["status"] == "hit" and c in keep:
            out["accepted"].append({**row, "why": keep[c]["why"], "until": keep[c]["until"]})
        else:
            out[r["status"]].append(row)
    for k in ("hit", "unchecked"):
        out[k].sort(key=lambda x: (not x["stop"], not x["early"], -x["score"], -x["severity"], int(x["code"][1:])))
    if prof.get("stage") == "building":
        split_later(out)
    for i in [x for x in out["hit"] if issues[x["code"]].get("after")]:  # テストがないうちは、テストの自動化より先にテストを作る
        first = [n for n, x in enumerate(out["hit"]) if x["code"] in issues[i["code"]]["after"]]
        if first and max(first) > out["hit"].index(i):
            out["hit"].insert(max(first), out["hit"].pop(out["hit"].index(i)))
    sturdy(out["hit"], seated)
    out["seated"], out["need"] = seated, need
    out["left"] = [p["id"] for p in people if p not in seated]
    return out


def write(r: dict, scan: dict, notes: dict, detail: str, idea: dict | None = None) -> str:
    """最初に読む報告。スマホで読み切れる長さにし、根拠の全部は詳細に置く。"""
    title = {p["id"]: p["title"] for p in r["seated"]}
    stages, spec = load(DATA / "issues.json")["stages"], load(DATA / "profile.json")
    L = [f"# アプリ開発の審査：{scan.get('root', '')}", "",
         f"問題 {len(r['hit'])}件、合格 {len(r['pass'])}件、**未確認 {len(r['unchecked'])}件**、直さないと決めたもの {len(r['accepted'])}件、対象外 {len(r['na'])}件。" + (f"作りかけとして見たので、{len(r['later'])}件は公開前に回した。" if r["later"] else ""), "",
         *([f"**{'・'.join(r['only'])}だけを見た報告。**" + (f"範囲の外に、公開を止めるものが{len(r['hidden_stop'])}件ある：{'、'.join(i['name'] for i in r['hidden_stop'])}" if r["hidden_stop"] else ""), ""] if r.get("only") else []),
         "## 先に直す3つ", ""]
    if any(i["stop"] for i in r["hit"]):
        L += ["**公開を止める**と付いたものは、直すまで出さない。", ""]
    for n, i in enumerate(r["hit"][:3], 1):
        guard = any(p["id"] == i["lead"] and p["stance"] == "guard" for p in r["seated"])
        who = title.get(i["lead"]) or (title[i["people"][0]] if i["people"] else "—")
        L += [f"{n}. {'**公開を止める**：' if i['stop'] else ''}**{i['name']}**（{i['code']}・{i['stage']}、手間：{i['effort']}）", f"    - 事実（{i['basis']}）：{i['evidence']}",
              f"    - 放っておくと：{i['trouble']}", f"    - {'狙ってくる人' if guard else '最初に困る人'}：{who}", f"    - 直し方：{i['fix']}",
              f"    - 順番の確かさ：4通りの数え方のうち{i['ways']}通りで上位5件"]
    if not r["hit"]:
        L.append("調べた範囲では見つからなかった。「問題がない」ではない。未確認の一覧を見る。")
    if r["unchecked"]:
        L += ["", "## 次に自分で確かめる3つ", ""]
        # 人が自分でできることだけを出す（点検する側の操作は詳細に置く）
        for i in [x for x in r["unchecked"] if x["hand"]][:3]:
            L += [f"- **{i['name']}**（{i['code']}）", f"    - 確かめ方：{i['look']}", f"    - 放っておくと：{i['trouble']}"]
    plan = {c: a for c, a in (idea or {}).get("decisions", {}).items() if str(a or "").strip()}
    if plan:
        L += ["", "## 構想で決めたことと、今の実物", ""]
        names = {c: i["name"] for c, i in load(DATA / "issues.json")["issues"].items()}
        for c, a in plan.items():
            now = ("**食い違いの疑い**：" + names[c] if any(i["code"] == c for i in r["hit"]) else "調べた範囲では食い違いなし" if any(i["code"] == c for i in r["pass"])
                   else "まだ確かめていない" if any(i["code"] == c for i in r["unchecked"]) else "この条件では対象外")
            L.append(f"- {a}（{c}）→ {now}")
    if r["later"]:
        L += ["", "## 公開前に見ること", "", f"作りかけなので、{len(r['later'])}件は後に回した：" + "、".join(f"{i['name']}（{i['code']}）" for i in r["later"])]
    L += ["", "## 決めてほしいこと", ""]
    decs = notes.get("decisions", [])
    L += [f"- {'（同意済み）' if d.get('confirmed') is True else '**（未確認）**'}{esc(d.get('what'))}。違っていたら：{esc(d.get('if_wrong'))}" for d in decs]
    if r["need"]:
        L.append(f"- 未回答の質問が{len(r['need'])}つ。答えると、座る人と対象が変わる：" + " ／ ".join(spec[k]["q"] for k in sorted(r["need"])))
    L += [f"- {x}" for x in r["overruled"]]
    if not decs and not r["need"] and not r["overruled"]:
        L.append("- 記録なし。審査では必ず何かを代わりに決めている。notes.json に書く")
    L += ["", "## 段階ごとの結果", "", "●は問題、？は未確認（問題なしではない）、○は調べて見つからなかったもの。", ""]
    for s, t in stages.items():
        if r.get("only") and s not in r["only"]:
            continue
        rows = [f"- ● {i['name']}（{i['code']}、手間：{i['effort']}）" for i in r["hit"] if i["stage"] == s]
        rows += [f"- ？ {i['name']}（{i['code']}）" for i in r["unchecked"] if i["stage"] == s]
        ok = [i["code"] for i in r["pass"] if i["stage"] == s]
        rows += [f"- ○ 見つからなかった問題：{len(ok)}件（{'、'.join(ok)}）"] if ok else []
        L += [f"### {s}（{t}）", ""] + (rows or ["- このアプリには当てはまらない"]) + [""]
    if r["accepted"]:
        L += ["## 直さないと決めたもの", ""] + [f"- **{i['name']}**（{i['code']}）：{i['why']}。見直す日：{i['until']}" for i in r["accepted"]] + [""]
    return "\n".join(L + foot(scan) + [f"- すべての根拠・直し方・人物像は `{detail}` にある"]) + "\n"


def foot(scan: dict) -> list[str]:
    return ["## 作り方と限界", "",
            f"- persona-appdev {VERSION}、測った日 {scan.get('date', '不明')}、対象の版 {scan.get('commit') or '不明'}、脆弱性の問い合わせ {'あり' if scan.get('audit') else 'なし'}",
            "- 「自動」は決まった書き方を探しただけ、「手で確認」は人か AI が見た、「壊して確認」は実際に動かした",
            "- 「公開を止める」、待ち時間や費用がかかるもの、残りの順。残りは仮定の重みで並べた目安。人物像は実際の利用者や専門家の代わりではない"]


def write_detail(r: dict, prof: dict, scan: dict, notes: dict) -> str:
    title = {p["id"]: p["title"] for p in r["seated"]}
    meta = load(DATA / "issues.json")
    names, stages = {c: i["name"] for c, i in meta["issues"].items()}, meta["stages"]
    L = [f"# 審査の詳細：{scan.get('root', '')}", "", "## 問題", ""]
    for s in stages:
        for i in [x for x in r["hit"] if x["stage"] == s]:
            if f"### {s}" not in L:
                L += [f"### {s}", ""]
            L += [f"- **{i['name']}**（{i['code']}、点 {i['score']}、手間：{i['effort']}）", f"    - 事実（{i['basis']}）：{i['evidence']}", f"    - 放っておくと：{i['trouble']}",
                  f"    - 困る人：{'、'.join(title[p] for p in i['people']) or 'この条件では、座っている人がいない'}", f"    - 直し方：{i['fix']}"]
        if f"### {s}" in L:
            L.append("")
    if not r["hit"]:
        L += ["- なし", ""]
    if r["later"]:
        L += ["## 公開前に見ること", ""] + [f"- **{i['name']}**（{i['code']}・{i['stage']}）：{i['fix']}" for i in r["later"]] + [""]
    L += ["## 未確認の調べ方", ""] + ([f"- **{i['name']}**（{i['code']}・{i['stage']}）：{i['look'] or i['evidence']}" for i in r["unchecked"]] or ["- なし"])
    L += ["", "## 合格と、合格が示していないこと", ""] + ([f"- **{i['name']}**（{i['code']}・{i['stage']}）は見つからない（{i['basis']}）：{i['evidence']}。示していないこと：{i['not_shown']}" for i in r["pass"]] or ["- なし"])
    L += ["", "## 予想と結果", ""]
    preds = notes.get("predictions", [])
    if preds:
        where = {i["code"]: k for k in ("hit", "pass", "unchecked", "accepted") for i in r[k]}
        label = {"hit": "見つかった", "accepted": "見つかった", "pass": "なかった", "unchecked": "**未確認**"}
        for p in preds:
            if p.get("code") not in names:
                raise SystemExit(f"notes の予想に知らない判定がある：{p.get('code')}")
            L.append(f"- {names[p['code']]}（{p['code']}）：{label.get(where.get(p['code']), '対象外')}。予想した人：{esc(p.get('by'))}、理由：{esc(p.get('why'))}")
        miss = [f"{i['name']}（{i['code']}）" for i in r["hit"] if i["code"] not in {p["code"] for p in preds}]
        L += ["", "予想していなかった問題：" + ("、".join(miss) or "なし")]
    else:
        L.append("記録なし。測る前の予想がないと、この結果への「やっぱり」は当てにならない。")
    L += ["", "## 代わりに決めたこと", ""] + ([f"- {esc(d.get('what'))}。ほかの選び方：{esc(d.get('instead_of'))}" for d in notes.get("decisions", [])] or ["- 記録なし"])
    L += ["", "## 手での確かめ直し", ""]
    L += [f"- {'一致' if s.get('agrees') is True else '**不一致**' if s.get('agrees') is False else '**未実施**'}：{esc(s.get('claim'))}。確かめ方：{esc(s.get('how'))}。見えたもの：{esc(s.get('seen'))}" for s in notes.get("spot_checks", [])] or ["記録なし。合格した項目も1つ含めて、3件以上を手で確かめる。"]
    L += ["", "## 座った人物像", ""] + [f"- **{p['title']}**（重み {p['weight']}）：{p['scene']}。聞くこと：{p['asks']}。納得する証拠：{p['proof']}。見落としがちなこと：{p['blind']}" for p in r["seated"]]
    L += ["", f"座らなかった人物像：{len(r['left'])}人。", "", "## 対象外", ""] + ([f"- {x['name']}（{x['code']}）：{x['why']}" for x in r["na"]] or ["- なし"])
    lim = "、".join(f"{k}={v}" for k, v in scan.get("limits", {}).items())
    return "\n".join(L + [""] + foot(scan) + [f"- 点は「重さ × 困る人の重みの和」。重さ、重み、基準値（{lim}）は仮定",
        f"- 答えた質問：{'、'.join(f'{k}={json.dumps(v, ensure_ascii=False)}' for k, v in prof.items() if not k.startswith('_')) or 'なし'}"]) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("profile", type=Path, nargs="?")
    ap.add_argument("scan", type=Path, nargs="?")
    ap.add_argument("--facts", type=Path)
    ap.add_argument("--mutate", type=Path)
    ap.add_argument("--notes", type=Path)
    ap.add_argument("--only", help="見る範囲を絞る。design（画面・使い勝手・見た目と名前）か、段階の名前をカンマで")
    ap.add_argument("--idea", type=Path, help="構想のときの idea.json。決めたことが実物で守られているかを並べる")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--questions", action="store_true")
    ap.add_argument("--lang", choices=lang.LANGS, default="ja", help="報告の言語 / report language / Sprache des Berichts")
    ap.add_argument("-o", "--out", type=Path, default=Path("REVIEW.md"))
    a = ap.parse_args()
    lang.use(a.lang)
    spec = load(DATA / "profile.json")
    if a.questions:
        for k, s in spec.items():
            print(lang.L.fill(f"{s['q']}  [{k}]\n    " + " / ".join(f"{j}={json.dumps(v)}" for j, v in zip(s["ja"], s["values"]))))
        return
    if not a.profile or not a.scan:
        ap.error("profile.json と scan.json が要る（質問は --questions）")
    prof, scan = load(a.profile), load(a.scan)
    notes = lang.L.keep_all(load(a.notes), ("code", "until"))
    facts, mutate, idea = lang.L.keep_all(load(a.facts)), load(a.mutate), load(a.idea)
    idea["decisions"] = lang.L.keep_all(idea.get("decisions", {}))
    for f in [*scan.get("facts", {}).values(), *([mutate] if mutate else [])]:
        f["evidence"] = lang.L.evidence(f["evidence"])
    check_profile(prof, spec)
    if prof.get("stage") == "idea":
        raise SystemExit("構想の段階では測る物がない。plan.py を使う")
    r = review(prof, scan, facts, mutate, notes, scan.get("date"))
    if a.only:
        stages = load(DATA / "issues.json")["stages"]
        pick = ["画面", "使い勝手", "見た目と名前"] if a.only == "design" else [lang.L.stage(s.strip(), stages) for s in a.only.split(",")]
        if set(pick) - set(stages):
            raise SystemExit(f"--only に知らない段階がある。使えるもの：design、{'、'.join(stages)}")
        r["hidden_stop"] = [i for i in r["hit"] if i["stop"] and i["stage"] not in pick]
        for k in ("hit", "pass", "unchecked", "accepted", "later"):
            r[k] = [i for i in r[k] if i["stage"] in pick]
        r["only"] = pick
        sturdy(r["hit"], r["seated"])  # 絞った範囲の中で数え直す
    detail = a.out.with_name(a.out.stem + "_detail" + a.out.suffix)
    a.out.write_text(lang.L.out(write(r, scan, notes, detail.name, idea)), encoding="utf-8")
    detail.write_text(lang.L.out(write_detail(r, prof, scan, notes)), encoding="utf-8")
    if a.json:
        a.json.write_text(json.dumps(lang.L.fill_all(r), ensure_ascii=False, indent=1), encoding="utf-8")
    print(lang.L.out(f"問題{len(r['hit'])}、合格{len(r['pass'])}、未確認{len(r['unchecked'])}、対象外{len(r['na'])}、人物像{len(r['seated'])} -> {a.out}、{detail.name}"))


if __name__ == "__main__":
    lang.run(main)
