#!/usr/bin/env python3
"""README と SKILL.md が実物と合っているかを調べる（書かれたパスがあるか、件数が正しいか、全ファイルが載っているか）。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ["README.md", "README.en.md", "README.de.md", "SKILL.md"]
size = lambda n, k=None: len((lambda d: d[k] if k else d)(json.loads((ROOT / "data" / n).read_text(encoding="utf-8"))))


def main() -> None:
    out = []
    counts = [(size("roster.json", "personas"), r"(\d+) ?種類の人物像|(\d+) archetypes|(\d+) Archetypen"),
              (size("issues.json", "issues"), r"D1[〜–-]D(\d+)"), (size("profile.json"), r"(\d+) ?問の質問|(\d+) questions|(\d+) Fragen")]
    for d in DOCS:
        t = (ROOT / d).read_text(encoding="utf-8")
        for p in sorted(set(re.findall(r"`((?:references|scripts|examples|data)/[^`\s]+)`", t))):
            if not (ROOT / p).exists():
                out.append(f"{d}: {p} がない")
        for n, pat in counts:
            for m in re.finditer(pat, t):
                got = int(next(x for x in m.groups() if x))
                if got != n:
                    out.append(f"{d}: 「{m.group(0)}」と書いてあるが、実物は {n}")
        for f in sorted([*(ROOT / "references").glob("*.md"), *(ROOT / "scripts").glob("*.py")]):
            if f.name not in t:
                out.append(f"{d}: {f.name} が載っていない")
    shape = {}
    for d in DOCS[:3]:
        t = (ROOT / d).read_text(encoding="utf-8")
        shape[d] = (len(re.findall(r"^## ", t, re.M)), len(re.findall(r"^python3 ", t, re.M)))
    if len(set(shape.values())) > 1:
        out.append(f"README の見出しとコマンドの数が言語でそろっていない: {shape}")
    print("\n".join(out) or "文書は実物と一致")
    sys.exit(bool(out))


if __name__ == "__main__":
    main()
