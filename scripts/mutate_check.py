#!/usr/bin/env python3
"""アプリの写しをわざと壊し、テストが気づくかを確かめる（判定 D3）。

使い方:
    python3 scripts/mutate_check.py <リポジトリ> mutations.json -o mutate.json

mutations.json:
    {"test": ["npm", "test"],
     "mutations": [{"name": "送料を1円ずらす", "file": "src/calc.js", "old": "return fee;", "new": "return fee + 1;"}]}

- 一時フォルダの写しだけを変える。元のファイルは変えない。
- まず壊す前のテストが通ることを確かめる。通らなければ止まる。
- old は、そのファイルにちょうど1回だけ出てくる文にする。
- test に書いたコマンドを実行するので、自分の、または信頼できるリポジトリだけで使う。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import lang

# Python は大きさと更新時刻が同じだと古い .pyc を使い、壊した版でなく元の版を試してしまう
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def run(cmd: list[str], cwd: Path, timeout: int) -> tuple[bool, str]:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=ENV)
        return r.returncode == 0, (r.stdout + r.stderr)[-400:]
    except subprocess.TimeoutExpired:
        return False, "時間切れ"
    except OSError as e:
        raise SystemExit(f"テストを実行できない：{e}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", type=Path)
    ap.add_argument("mutations", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("mutate.json"))
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--lang", choices=lang.LANGS, default="ja", help="画面の文の言語 / language of the messages")
    a = ap.parse_args()
    lang.use(a.lang)
    spec = json.loads(a.mutations.read_text(encoding="utf-8"))
    root = a.repo.resolve()
    if not spec.get("mutations"):
        raise SystemExit("mutations が空")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "app"
        shutil.copytree(root, work, ignore=shutil.ignore_patterns(".git", "node_modules", ".venv", "venv", "dist", "__pycache__"))
        if (root / "node_modules").is_dir():
            (work / "node_modules").symlink_to(root / "node_modules")
        ok, tail = run(spec["test"], work, a.timeout)
        if not ok:
            raise SystemExit(f"壊す前のテストが通らない。先に直す。\n{tail}")
        out = []
        for m in spec["mutations"]:
            p = (work / m["file"]).resolve()
            if not p.is_relative_to(work.resolve()) or not p.is_file():
                raise SystemExit(f"{m['file']}: 写しの中にない")
            orig = p.read_text(encoding="utf-8")
            if orig.count(m["old"]) != 1:
                raise SystemExit(f"{m['name']}: old が {m['file']} に{orig.count(m['old'])}回出てくる。1回だけ出る文にする")
            p.write_text(orig.replace(m["old"], m["new"]), encoding="utf-8")
            still_ok, tail = run(spec["test"], work, a.timeout)
            p.write_text(orig, encoding="utf-8")
            out.append({"name": m["name"], "file": m["file"], "noticed": not still_ok, "tail": "" if still_ok else tail})
    missed = [m["name"] for m in out if not m["noticed"]]
    ev = f"{len(out)}通り壊して、{len(out) - len(missed)}通りに気づいた" + (f"。気づかなかった：{'、'.join(missed)}" if missed else "")
    a.out.write_text(json.dumps({"status": "hit" if missed else "pass", "evidence": ev, "mutations": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{lang.L.fill(lang.L.evidence(ev))} -> {a.out}")


if __name__ == "__main__":
    lang.run(main)
