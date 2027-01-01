#!/usr/bin/env python3
"""報告を英語とドイツ語で出す（--lang en / --lang de）。日本語の文を元とし、訳は data/lang/ に置く。

- 判定・人物像・質問は、番号で訳に差し替える
- 自動の結果と報告の枠は、data/lang/*.json の evidence と frame の対応表で置き換える。<n> は数字、<d> は日付、<x> は任意の文
- 利用者が書いた文（facts・notes・idea）と、アプリから引用した「」の中は訳さない
- 訳がない文は日本語のまま残る。examples/selftest.sh が残りを見つける
標準ライブラリだけで動く。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
LANGS = ["ja", "en", "de"]
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HOLE = re.compile("\ue000(\\d+)\ue001")
MARKS = [("、", ", "), ("。", ". "), ("：", ": "), ("（", " ("), ("）", ")"), (" ／ ", " / "), ("・", ", "), ("「", '"'), ("」", '"')]


class Lang:
    def __init__(self, code: str = "ja"):
        self.code, self.kept = code, []
        if code == "ja":
            return
        self.t = json.loads((DATA / "lang" / f"{code}.json").read_text(encoding="utf-8"))
        self.rules = {k: [self.rule(a, b) for a, b in sorted(self.t[k], key=lambda r: -len(re.sub(r"<[nxd]>", "", r[0])))] for k in ("frame", "evidence")}

    @staticmethod
    def rule(a: str, b: str) -> tuple:
        end = a.endswith("$")
        pat = re.escape(a.removesuffix("$")).replace("<n>", r"(\d+)").replace("<d>", r"([\d-]+)").replace("<x>", "(.+?)")
        return re.compile(pat + ("$" if end else ""), re.M), b

    def keep(self, s):
        """この後の置き換えで触らない文にする。"""
        if self.code == "ja" or not isinstance(s, str) or not s.strip():
            return s
        self.kept.append(s)
        return f"\ue000{len(self.kept) - 1}\ue001"

    def keep_all(self, x, skip: tuple = ()):
        if isinstance(x, dict):
            return {k: v if k in skip else self.keep_all(v, skip) for k, v in x.items()}
        return [self.keep_all(v, skip) for v in x] if isinstance(x, list) else self.keep(x)

    def swap(self, text: str, kind: str) -> str:
        for pat, new in self.rules[kind]:
            text = pat.sub(new, text)
        for a, b in MARKS:
            text = text.replace(a, b)
        # 置き換えでできた余分な空白を詰める（行の頭の字下げは残す）
        text = re.sub(r"(?<=\S) {2,}", " ", text)
        text = re.sub(r" +([,.;:)])(?=\s|$)", r"\1", text)
        return re.sub(r"(?<=\() +| +$", "", text, flags=re.M)

    def evidence(self, s: str) -> str:
        """自動の結果の文。アプリから引用した「」の中は、元のまま残す。"""
        if self.code == "ja" or not s:
            return s
        s = re.sub(r"「([^」]*)」", lambda m: self.keep(f'"{m.group(1)}"') if m.group(1).strip() else '""', s)
        return self.keep(self.swap(s, "evidence"))

    def data(self, name: str, d: dict) -> dict:
        """data/ の日本語の文を訳に差し替える。"""
        if self.code == "ja":
            return d
        if name == "issues.json":
            for c, i in d["issues"].items():
                i.update(self.keep_all(self.t["issues"][c]))
        elif name == "roster.json":
            for p in d["personas"]:
                p.update(self.keep_all(self.t["people"][p["id"]]))
        elif name == "profile.json":
            for k, q in d.items():
                q.update(self.keep_all(self.t["questions"][k]))
        elif name == "concept.json":
            d["core"] = {k: self.keep(self.t["core"][k]) for k in d["core"]}
            for q in d["questions"]:
                q.update(self.keep_all(self.t["concept"][q["code"]]))
        return d

    def fill(self, s: str) -> str:
        while HOLE.search(s):
            s = HOLE.sub(lambda m: self.kept[int(m.group(1))], s)
        return s

    def fill_all(self, x):
        if isinstance(x, dict):
            return {k: self.fill_all(v) for k, v in x.items()}
        return [self.fill_all(v) for v in x] if isinstance(x, list) else self.fill(x) if isinstance(x, str) else x

    def stage(self, name: str, stages: dict) -> str:
        """--only で、訳した段階の名前も使えるようにする。"""
        return next((s for s in stages if self.code != "ja" and self.out(s).lower() == name.lower()), name)

    def out(self, text: str) -> str:
        """できあがった報告や画面の文を、選んだ言語にする。"""
        if self.code == "ja":
            return text
        text = self.fill(self.swap(text, "frame"))
        return re.sub(r"([?!.])[.:](?=\s|$)", r"\1", text)


L = Lang()


def use(code: str) -> None:
    global L
    L = Lang(code)


def run(main) -> None:
    """途中で止めるときの文も、選んだ言語で出す。"""
    try:
        main()
    except SystemExit as e:
        raise SystemExit(L.out(e.code) if isinstance(e.code, str) else e.code)
