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

# スマホとデスクトップ（架空）。*_bad は欠点入り、*_good は直した版
PL = "<plist><dict><key>NSCameraUsageDescription</key><string>{}</string></dict></plist>\n"
IOS = {"README.md": "# memo\n\nXcode で開いて動かす。\n", "App/Camera.swift": "import AVFoundation\nlet s = AVCaptureSession()\nlet l = CLLocationManager()\n"}
DROID = {"README.md": "# memo\n\n```\n./gradlew build\n```\n"}
MAN = '<manifest><uses-permission android:name="android.permission.CAMERA"/>{}</manifest>\n'
DESK = {"main.js": "const { app } = require('electron')\n", "package.json": json.dumps({"name": "d", "version": "1.0.0", "scripts": {"dist": "electron-builder"}, "devDependencies": {"electron-builder": "26.0.0"}})}
PLATFORM = {
    "ios_bad": {**IOS, "App/Info.plist": PL.format("TODO")},
    "ios_good": {**IOS, "App/Info.plist": PL.format("領収書を撮って文字を読み取るために使います").replace("</dict>", "<key>NSLocationWhenInUseUsageDescription</key><string>撮った場所をメモに残すために使います</string></dict>")},
    "android_bad": {**DROID, "app/src/main/AndroidManifest.xml": MAN.format('<uses-permission android:name="android.permission.READ_CONTACTS"/>'), "app/src/main/A.kt": "val c = ProcessCameraProvider\n", "release.jks": "x"},
    "android_good": {**DROID, "app/src/main/AndroidManifest.xml": MAN.format(""), "app/src/main/A.kt": "val c = ProcessCameraProvider\n"},
    "desktop_bad": {**DESK, "README.md": "# d\n\n```\nnpm run dist\n```\n"},
    "desktop_good": {**DESK, "README.md": "# d\n\n```\nnpm run dist\n```\n\nWindows では SmartScreen の警告が出ます。理由と開き方は次のとおり。\n", "update.js": "const { autoUpdater } = require('electron-updater')\n"},
}

# 見た目・導線・名前（架空）
CREAM = "body{background:#faf9f5;color:#222}h1{font-family:Georgia,serif}a{color:#d97757}" + "".join(f".e{i}{{letter-spacing:.14em;text-transform:uppercase}}" for i in range(5))
PURPLE = "body{font-family:Inter,sans-serif}.h{background:linear-gradient(135deg,#667eea,#764ba2);-webkit-background-clip:text;background-clip:text}" + "".join(f".c{i}{{border-radius:16px;box-shadow:0 4px 12px rgba(0,0,0,.08)}}.c{i}:hover{{transform:translateY(-4px)}}" for i in range(6))
PLAIN = "body{background:#fff;color:#12304a}h1{font-size:28px}.wheel{background:conic-gradient(#ff3b30,#ffd60a,#34c759,#0a84ff,#bf5af2,#ff3b30)}"
PAGE = '<html lang="ja"><title>{t}</title><style>{c}</style><h1 id="top">{t}</h1>{b}</html>\n'
PLATFORM.update({
    "cream": {"README.md": "# こんだて帳\n\nnpm run dev\n", "index.html": PAGE.format(t="Kitchen Flow", c=CREAM, b='<a href="#none">献立を見る</a><a href="old.html">使い方</a><button>保存</button><button>セーブ</button><button>送信</button><a href="#top">詳細</a>')},
    "purple": {"README.md": "# x\n\nnpm run dev\n", "index.html": PAGE.format(t="x", c=PURPLE, b="")},
    "plain": {"README.md": "# こんだて帳\n\nnpm run dev\n", "index.html": PAGE.format(t="こんだて帳", c=PLAIN, b='<a href="#top">先頭へ戻る</a><button>献立を保存する</button><button>材料を足す</button>')},
})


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
    for name, files in PLATFORM.items():
        make(out / name, files, ["最初の版を作る：自分用のメモを写真から残すため"])
    make(out / "weak", {**GOOD, "tests/test_calc.py": WEAK}, ["テストを足す：料金が出ることを確かめる"])
