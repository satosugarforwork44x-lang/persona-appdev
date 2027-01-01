#!/usr/bin/env python3
"""自己テスト用の小さな架空アプリを2つ作る。bad は欠点入り、good は直した版。鍵は偽物で、実行時に組み立てる。"""
import json
import subprocess
import sys
from pathlib import Path

CALC = "def fee(size_cm, weight_kg):\n    if size_cm <= 60 and weight_kg <= 2:\n        return 700\n    if size_cm <= 80:\n        return 900\n    return 1200\n"
WEAK = "import calc\n\nassert calc.fee(60, 2) is not None\nassert calc.fee(80, 1) > 0\nassert calc.fee(100, 1) > 0\n"
STRONG = "import calc\n\nassert calc.fee(60, 2) == 700\nassert calc.fee(61, 2) == 900\nassert calc.fee(60, 2.1) == 900\nassert calc.fee(80, 1) == 900\nassert calc.fee(81, 1) == 1200\n"
FAKE = "AKIA" + "ABCDEFGHIJKLMNOP"

BAD = {
    "calc.py": CALC, "app.py": "import os\n\n\ndef show(name):\n    os.system('echo ' + name)\n\n\ndef load(p):\n    try:\n        return open(p).read()\n    except Exception:\n        pass\n",
    "config.py": f'KEY = "{FAKE}"\n', "requirements.txt": "requests>=2.0\n",
    "package.json": json.dumps({"name": "demo", "version": "1.0.0", "license": "MIT", "scripts": {"dev": "x"}, "dependencies": {"left-pad-demo": "1.0.0"}}),
    "README.md": "# demo\n\n```\nnpm run build\npython3 tools/missing.py\n```\n",
    "index.html": '<html><meta name="viewport" content="width=device-width, user-scalable=no"><style>a{outline:none}@keyframes x{to{top:0}}</style><img src="a.png"><script src="https://cdn.demo-host.test/a.js"></script></html>\n',
    "style.css": "".join(f".c{i}{{color:#{i:02x}{i:02x}ff;}}\n" for i in range(30)), ".nvmrc": "18\n", "hero.png": "x" * 700_000,
    "store.py": "import os\nimport sqlite3\nimport urllib.request\n\nURL = os.environ['DEMO_URL']\ndb = sqlite3.connect('a.db')\ndb.execute('CREATE TABLE memo (t TEXT)')\nurllib.request.urlopen(URL)\n",
    ".github/workflows/deploy.yml": "on: push\njobs:\n  d:\n    steps:\n      - uses: someone/upload@v1\n",
}
GOOD = {
    "calc.py": CALC, "tests/test_calc.py": STRONG, "requirements.txt": "requests==2.32.0\n", "LICENSE": "MIT\n", "CHANGELOG.md": "# 1.0.0\n",
    "docs/decisions.md": "# なぜ3区分か\n", "README.md": "# demo\n\n```\npython3 tests/test_calc.py\n```\n",
    ".github/workflows/test.yml": "on: push\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python3 tests/test_calc.py\npermissions:\n  contents: read\n",
    ".github/dependabot.yml": "version: 2\n", "pyproject.toml": "[project]\nrequires-python = '>=3.12'\n[tool.ruff]\n", ".env.example": "DEMO_URL=\n",
    "tests/test_flow.py": "from playwright.sync_api import sync_playwright  # 架空の例\n",
    "store.py": "import os\nimport sqlite3\nimport urllib.request\n\nURL = os.environ['DEMO_URL']\ndb = sqlite3.connect('a.db')\ndb.execute('PRAGMA user_version = 1')\nurllib.request.urlopen(URL, timeout=5)\n",
    "_headers": "/*\n  Content-Security-Policy: default-src 'self'\n", "index.html": '<html lang="ja"><p>demo</p><img src="a.png" alt="見本"></html>\n',
}


def make(root: Path, files: dict, subjects: list) -> None:
    root.mkdir(parents=True)
    git = ["git", "-c", "user.name=demo", "-c", "user.email=demo@example.invalid", "-c", "commit.gpgsign=false", "-C", str(root)]
    subprocess.run([*git, "init", "-q"], check=True)
    for n, t in files.items():
        (root / n).parent.mkdir(parents=True, exist_ok=True)
        (root / n).write_text(t, encoding="utf-8")
    subprocess.run([*git, "add", "-A"], check=True)
    for s in subjects:
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", s], check=True)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    make(out / "bad", BAD, ["Add files via upload"] * 6)
    make(out / "good", GOOD, ["送料を3区分にする：実例の9割が80cm以下のため"])
    make(out / "weak", {**GOOD, "tests/test_calc.py": WEAK}, ["テストを足す：料金が出ることを確かめる"])
