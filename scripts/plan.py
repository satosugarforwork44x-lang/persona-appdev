#!/usr/bin/env python3
"""構想を点検する（まだコードがないとき）。測る物がないので、合否や点は付けない。

使い方:
    python3 scripts/plan.py --template -o idea.json        # 書き込む用紙
    python3 scripts/plan.py profile.json idea.json -o PLAN.md [--lang en|de]

idea.json:
    {"name": "…", "core": {"who": "…", …}, "decisions": {"D23": "Web にする。理由は…"}}
空の項目は「まだ決まっていない」として出す。代わりに埋めない。
完成したら review.py に --idea idea.json を渡すと、決めたことが実物で守られているかを並べる。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import lang
from review import DATA, VERSION, applies, check_profile, load

KINDS = ["後から変えにくい", "待ち時間・費用", "最初の版の前に"]


def split(data: dict, prof: dict) -> tuple[list[dict], list[str]]:
    """当てはまるとわかっている問いと、それを決めるために先に聞く質問の項目。否定されたものは聞かない。"""
    asked, first = [], []
    for q in data["questions"]:
        ok, need = applies(q["applies"], prof)
        if ok:
            asked.append(q)
        elif need:
            first += sorted(need)
    return sorted(asked, key=lambda q: KINDS.index(q["kind"])), list(dict.fromkeys(first))


def check_idea(idea: dict, data: dict) -> None:
    codes = {q["code"] for q in data["questions"]}
    bad = [f"core.{k}: 知らない項目" for k in idea.get("core", {}) if k not in data["core"]]
    bad += [f"decisions.{k}: 構想の問いにない判定" for k in idea.get("decisions", {}) if k not in codes]
    bad += [f"{k}: 知らない項目" for k in idea if k not in {"name", "core", "decisions"}]
    if bad:
        raise SystemExit("idea の誤り：\n" + "\n".join(bad))


def write(prof: dict, idea: dict, data: dict) -> tuple[str, int]:
    core, dec = idea.get("core", {}), idea.get("decisions", {})
    asked, first = split(data, prof)
    spec = load(DATA / "profile.json")
    open_core = [k for k in data["core"] if not str(core.get(k) or "").strip()]
    todo = [q for q in asked if not str(dec.get(q["code"]) or "").strip()]
    done = [q for q in asked if q not in todo]
    L = [f"# 構想の点検：{idea.get('name') or '名前はまだない'}", "", f"構想の芯は6つのうち{6 - len(open_core)}つ、作る前の問いは{len(asked)}件のうち{len(done)}件が決まっている。", ""]
    if open_core:
        L += ["## まず決める：構想の芯", "", "ここが空いたまま細かい設計に進むと、作り終えてから使われない理由に気づく。", ""] + [f"- {data['core'][k]}" for k in open_core] + [""]
    if first:
        L += ["## 先に答えてほしいこと", "", "答えによって、決めることが増えたり減ったりする。", ""] + [f"- {spec[k]['q']}" for k in first] + [""]
    L += ["## 次に決める3つ", ""]
    for n, q in enumerate(todo[:3], 1):
        L += [f"{n}. **{q['q']}**（{q['kind']}）", f"    - 後からだと：{q['later']}", f"    - 考え方：{q['hint']}"]
    if not todo:
        L.append("作る前の問いは、すべて答えがある。答えが正しいかは、まだ確かめていない。")
    L += ["", "## 最初の版", "", f"- 通す流れ：{core.get('flow') or '（まだ）'}", f"- 作らないもの：{core.get('not_doing') or '（まだ）'}",
          "- この1本が動くまで、ほかの機能は足さない", "", "## 先に始める準備", ""]
    L += [f"- {q['q']}（{'決めた：' + dec[q['code']] if q in done else 'まだ'}）" for q in asked if q["kind"] == "待ち時間・費用" and q not in todo[:3]] or [
        "- 上の3つに入れた" if any(q["kind"] == "待ち時間・費用" for q in todo[:3]) else "- 待ち時間や費用がかかるものは、今の答えの範囲では見つからない"]
    rest = [q for q in todo[3:] if q["kind"] != "待ち時間・費用"]
    if rest:
        L += ["", "## その後でよい問い", ""] + [f"- {q['q']}" for q in rest]
    if done or len(open_core) < 6:
        L += ["", "## 決めたこと", ""] + [f"- {t}：{core[k]}" for k, t in data["core"].items() if k not in open_core and k not in ("flow", "not_doing")]
        L += [f"- {q['q']}：{dec[q['code']]}" for q in done if q["kind"] != "待ち時間・費用"]
    L += ["", "## この点検の限界", "", f"- persona-appdev {VERSION}、構想の段階。測った物はないので、合否も点もない", "- 使う人がいるか、売れるかは、ここではわからない。使う人は persona-builder、事業は persona-biz で見る",
          "- ストアや署名の決まりと金額は変わる。公式のページで確かめる", "- 作り始めるかどうかは、持ち主が決める"]
    return "\n".join(L) + "\n", len(todo)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("profile", type=Path, nargs="?")
    ap.add_argument("idea", type=Path, nargs="?")
    ap.add_argument("--template", action="store_true")
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--lang", choices=lang.LANGS, default="ja", help="報告の言語 / report language / Sprache des Berichts")
    a = ap.parse_args()
    lang.use(a.lang)
    data = load(DATA / "concept.json")
    if a.template:
        out = a.out or Path("idea.json")
        if out.exists():
            raise SystemExit(f"{out} はもうある。上書きしない")
        out.write_text(json.dumps({"name": "", "core": dict.fromkeys(data["core"], ""), "decisions": {q["code"]: "" for q in data["questions"]}}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"-> {out}")
        return
    if not a.profile or not a.idea:
        ap.error("profile.json と idea.json が要る（用紙は --template）")
    prof, idea = load(a.profile), load(a.idea)
    check_profile(prof, load(DATA / "profile.json"))
    check_idea(idea, data)
    text, left = write(prof, lang.L.keep_all(idea), data)
    out = a.out or Path("PLAN.md")
    out.write_text(lang.L.out(text), encoding="utf-8")
    print(lang.L.out(f"まだ決まっていない問い{left}件 -> {out}"))


if __name__ == "__main__":
    lang.run(main)
