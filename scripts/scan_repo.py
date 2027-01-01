#!/usr/bin/env python3
"""リポジトリを読み、数えられる事実を集める（persona-appdev の「先に測る」部分）。

使い方:
    python3 scripts/scan_repo.py <リポジトリのフォルダ> -o scan.json [--logic "src/engine/*.js"] [--audit]

読むだけで、対象のファイルは変えない。対象のコードも実行しない。
--audit は npm audit / pip-audit を呼ぶ（部品名と版だけを問い合わせ先に送る。ネットワークが要る）。
鍵らしい文字列は、場所と種類だけを書き、値は書かない。
標準ライブラリだけで動く（git があれば履歴も読む）。

結果の status: hit=見つかった / pass=調べて見つからなかった / unchecked=調べられなかった / na=このリポジトリには関係しない
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import re
import shutil
import subprocess
from pathlib import Path

LIMITS = {"file_lines": 600, "vague_share": 0.3, "vague_min": 5, "asset_kb": 500, "colors": 24, "eol_days": 180}  # すべて仮定
CODE = {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".vue", ".svelte", ".py", ".rb", ".go", ".rs", ".java", ".kt", ".swift", ".php", ".cs", ".dart"}
SKIP = re.compile(r"(^|/)(node_modules|vendor|third_party|dist|build|\.venv|venv|__pycache__|\.git)(/|$)|\.min\.(js|css)$|\.bundle\.js$")
TEST = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)/|(^|/)(test_[^/]+|[^/]+_test|[^/]+\.(test|spec))\.[a-z]+$|(^|/)selftest", re.I)
LOGIC = re.compile(r"(^|/)(engine|core|calc|logic|domain|rules|physics|solver)(/|\.|_)|(^|/)[^/]*(calc|engine|solver|pricing|score)[^/]*\.[a-z]+$", re.I)
SECRETS = {
    "AWS のキー": r"\bAKIA[0-9A-Z]{16}\b", "GitHub のトークン": r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b",
    "秘密鍵": r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----", "Google のキー": r"\bAIza[0-9A-Za-z_\-]{35}\b",
    "Slack のトークン": r"\bxox[abprs]-[A-Za-z0-9-]{10,}", "Stripe の本番キー": r"\b[sr]k_live_[A-Za-z0-9]{16,}\b",
    "AI サービスのキー": r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{32,}\b",
    "値の入ったパスワード": r"""(?i)\b(?:password|passwd|secret|api_?key|access_?token)\b["']?\s*[:=]\s*["'](?!\s*["'])[^"'\s$<{]{8,}["']""",
}
RISKY = {
    "eval / new Function": r"(?<![\w.])eval\s*\(|new Function\s*\(", "document.write": r"document\.write\s*\(",
    "v-html / dangerouslySetInnerHTML": r"\bv-html=|dangerouslySetInnerHTML", "shell=True": r"shell\s*=\s*True",
    "os.system": r"\bos\.system\s*\(", "pickle.load": r"\bpickle\.loads?\s*\(", "全アドレスで待ち受け": r"""["']0\.0\.0\.0["']""",
    "証明書の確認を切る": r"verify\s*=\s*False|rejectUnauthorized\s*:\s*false",
}
SWALLOW = [r"except[^\n:]*:\s*(?:#[^\n]*)?\n?\s*pass\b(?!\s*#)", r"catch\s*(?:\([^)]*\))?\s*\{\s*\}"]
VAGUE = re.compile(r"^(add files via upload|create \S+|update \S+|delete \S+|rename \S+.*|wip|fix|fixes|update|updates|changes|test|commit|修正|更新|変更|\.)\.?$", re.I)
HOST_SKIP = re.compile(r"^(www\.w3\.org|schemas?\.|localhost|127\.|example\.|json-schema\.org|registry\.npmjs\.org)")
README_NPM = re.compile(r"\bnpm (?:run )([\w:.-]+)|\b(?:yarn|pnpm) (?:run )?([\w:.-]+)")
PM_WORDS = {"install", "add", "i", "ci", "test", "start", "create", "dlx", "init", "remove", "exec", "run", "audit"}


def sh(cmd: list[str], cwd: Path, timeout: int = 120) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def listing(root: Path) -> list[str]:
    r = sh(["git", "ls-files", "-z"], root)
    if r and r.returncode == 0 and r.stdout:
        names = r.stdout.split("\0")
    else:
        names = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()]
    return sorted(n for n in names if n and not SKIP.search(n) and (root / n).is_file() and not (root / n).is_symlink())


def read(p: Path) -> str:
    try:
        b = p.read_bytes()
    except OSError:
        return ""
    return "" if b"\0" in b[:4096] or len(b) > 3_000_000 else b.decode("utf-8", "replace")


def line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def some(xs: list, n: int = 5) -> str:
    return "、".join(map(str, xs[:n])) + (f" ほか{len(xs) - n}件" if len(xs) > n else "")


def call_text(text: str, start: int) -> str:
    """開きかっこから、対応する閉じかっこまで（長くても 1500 字）。"""
    depth = 0
    for i, ch in enumerate(text[start:start + 1500]):
        depth += (ch == "(") - (ch == ")")
        if depth == 0 and ch == ")":
            return text[start:start + i + 1]
    return text[start:start + 1500]


def lifecycle(names: list[str], texts: dict, pkg: dict, today: dt.date) -> tuple[str, str]:
    """D24：書かれた実行環境の版を、サポート期限の表と比べる。"""
    eol = json.loads((Path(__file__).resolve().parent.parent / "data" / "eol.json").read_text(encoding="utf-8"))
    found = []  # (言語, 版, 場所)
    for n in names:
        b, t = Path(n).name, texts[n]
        if b in {".nvmrc", ".node-version"}:
            found += [("node", m, n) for m in re.findall(r"^v?(\d+)", t.strip())[:1]]
        if b in {".python-version", "runtime.txt"}:
            found += [("python", m, n) for m in re.findall(r"(3\.\d+)", t)[:1]]
        if b == "pyproject.toml":
            found += [("python", m, n) for m in re.findall(r"requires-python\s*=\s*[\"'][^\"'\d]*(3\.\d+)", t)]
        if re.match(r"\.github/workflows/.+\.ya?ml$", n):
            found += [("node", m, n) for m in re.findall(r"node-version:\s*[\"']?(\d+)", t)] + [("python", m, n) for m in re.findall(r"python-version:\s*[\"']?(3\.\d+)", t)]
    m = re.search(r"\d+", str(pkg.get("engines", {}).get("node", "")))
    if m:
        found.append(("node", m.group(0), "package.json の engines"))
    if not found:
        for n in names:
            if re.match(r"readme[^/]*\.(md|txt|rst)$", n, re.I):
                found += [("python", m, n) for m in re.findall(r"Python\s*(3\.\d+)", texts[n])[:1]] + [("node", m, n) for m in re.findall(r"Node(?:\.js)?\s*v?(\d{2})\b", texts[n])[:1]]
    if not found:
        uses = pkg or any(n.endswith(".py") for n in names)
        return ("hit", "Node.js や Python の版が、どこにも書かれていない") if uses else ("na", "版を決める実行環境が見つからない")
    bad, ok = [], []
    for lang, v, where in dict.fromkeys(found):
        end = eol[lang].get(v)
        if not end:
            ok.append(f"{lang} {v}（{where}、期限の表にない版）")
            continue
        days = (dt.date.fromisoformat(end) - today).days
        msg = f"{lang} {v}（{where}、期限 {end}）"
        (bad if days <= LIMITS["eol_days"] else ok).append(msg + ("は終了済み" if days < 0 else f"は残り{days}日" if days <= LIMITS["eol_days"] else ""))
    tail = f"。期限の表は {eol['as_of']} 時点"
    return ("hit", some(bad) + tail) if bad else ("pass", some(ok) + tail)


def scan(root: Path, logic_globs: list[str], audit: bool, today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    names = listing(root)
    texts = {n: read(root / n) for n in names}
    code = [n for n in names if Path(n).suffix in CODE and texts[n]]
    tests = [n for n in code + [n for n in names if n.endswith(".sh")] if TEST.search(n)]
    src = [n for n in code if n not in tests]
    f: dict[str, dict] = {}

    def put(c: str, status: str, evidence: str, where: list | None = None):
        f[c] = {"status": status, "evidence": evidence, "where": (where or [])[:20]}

    def grep(files, pats: dict) -> list[str]:
        out = []
        for n in files:
            for label, pat in pats.items():
                for m in re.finditer(pat, texts[n]):
                    out.append(f"{n}:{line(texts[n], m.start())}（{label}）")
        return out

    pkgs = {}
    for n in names:
        if Path(n).name == "package.json":
            try:
                pkgs[n] = json.loads(texts[n])
            except json.JSONDecodeError:
                pass
    pkg = pkgs.get("package.json", {})
    scripts = pkg.get("scripts", {})

    # D1 中心部分のテスト
    logic = [n for n in src if any(fnmatch.fnmatch(n, g) for g in logic_globs)] if logic_globs else [n for n in src if LOGIC.search(n)]
    test_text = "\n".join(texts[t] for t in tests)
    if not logic:
        put("D1", "unchecked", "計算・判定のファイルを名前から見つけられなかった。--logic で指定する")
    else:
        bare = [n for n in logic if not re.search(rf"\b{re.escape(Path(n).stem)}\b", test_text)]
        if bare:
            put("D1", "hit", f"テスト用のファイルは{len(tests)}件。中心部分{len(logic)}件のうち{len(bare)}件は、テストに名前が出てこない：{some(bare)}", bare)
        else:
            put("D1", "pass", f"中心部分{len(logic)}件すべての名前がテストに出てくる")

    # D2 自動実行
    ci = [n for n in names if re.match(r"\.github/workflows/.+\.ya?ml$|\.gitlab-ci\.yml$|\.circleci/|azure-pipelines\.yml$|Jenkinsfile$", n)]
    runs = [n for n in ci if re.search(r"test|build|check|lint", texts[n], re.I)]
    put("D2", "pass" if runs else "hit", f"自動実行の設定：{some(runs)}" if runs else "リポジトリの中に自動実行の設定がない（公開先の画面で設定したビルドは見えない）")

    # D6 版の固定
    lock = [n for n in names if Path(n).name in {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock", "poetry.lock", "uv.lock", "Pipfile.lock", "Cargo.lock", "go.sum", "Gemfile.lock", "Podfile.lock", "Package.resolved", "pubspec.lock", "gradle.lockfile"}]
    loose = []
    for n, p in pkgs.items():
        if (p.get("dependencies") or p.get("devDependencies")) and not any(Path(x).parent == Path(n).parent or Path(x).parent == Path(".") for x in lock):
            loose.append(f"{n}（lock なし）")
    reqs = [n for n in names if re.search(r"(^|/)requirements[^/]*\.txt$", n)]
    for n in reqs:
        for raw in texts[n].splitlines():
            r = raw.split("#")[0].split(";")[0].strip()
            if r and not r.startswith("-") and "==" not in r and " @ " not in r:
                loose.append(f"{n}（{r}）")
    if pkgs or reqs or lock:
        put("D6", "hit" if loose else "pass", f"固定されていない：{some(loose)}" if loose else f"固定されている（{some(lock + reqs)}）", loose)
    else:
        put("D6", "unchecked", "部品の一覧ファイルが見つからない（部品なし、または未対応の形式）")

    # D7 鍵
    sec = grep([n for n in names if texts[n] and not n.endswith((".lock", "package-lock.json"))], SECRETS)
    env = [n for n in names if re.search(r"(^|/)\.env(\.(?!example|sample|template)\w+)?$", n)]
    sec += [f"{n}（.env がそのまま入っている）" for n in env]
    sec += [f"{n}（署名の鍵のファイル）" for n in names if re.search(r"\.(jks|keystore|p12|pfx|p8|mobileprovision)$", n, re.I) and not n.endswith("debug.keystore")]
    put("D7", "hit" if sec else "pass", f"候補{len(sec)}件（値は書かない）：{some(sec)}" if sec else f"{len(names)}ファイルに、決まった形の鍵は見つからない", sec)

    # D8 手順書
    readme = [n for n in names if re.match(r"readme[^/]*\.(md|txt|rst)$", n, re.I)]
    bad = []
    if not readme:
        put("D8", "hit", "README がない")
    else:
        rt = "\n".join(texts[n] for n in readme)
        if pkg:
            for m in README_NPM.finditer(rt):
                s = m.group(1) or m.group(2)
                if s not in scripts and s not in PM_WORDS:
                    bad.append(f"`{m.group(0)}`（package.json にない）")
        for m in re.finditer(r"\b(?:python3?|node|bash|sh)\s+((?:[\w.-]+/)*[\w.-]+\.(?:py|js|mjs|sh))\b", rt):
            path = m.group(1).removeprefix("./")
            if path not in names and not any(x.endswith("/" + path) for x in names):
                bad.append(f"`{m.group(0)}`（ファイルがない）")
        bad = list(dict.fromkeys(bad))
        has_run = bool(re.search(r"npm |yarn |pnpm |python3? |pip |cargo |go run|docker |make |npx |xcodebuild|Xcode|gradlew|flutter |swift |dotnet ", rt))
        if bad:
            put("D8", "hit", f"README にあるのに存在しない：{some(bad)}", bad)
        elif code and not has_run:
            put("D8", "hit", "README に、動かすためのコマンドが見つからない")
        else:
            put("D8", "pass", "README のコマンドは、名前を確かめた範囲では存在する")

    # D9 大きさ
    big = sorted(((texts[n].count("\n") + 1, n) for n in src if texts[n].count("\n") + 1 > LIMITS["file_lines"]), reverse=True)
    put("D9", "hit" if big else "pass", (f"{LIMITS['file_lines']}行超：" + some([f"{n}（{c}行）" for c, n in big])) if big else f"{LIMITS['file_lines']}行を超えるファイルはない（{len(src)}件中）", [n for _, n in big])

    # D10・D20 履歴
    log = sh(["git", "log", "--no-merges", "--format=%an%x1f%s%x1f%b%x1e"], root)
    commits = [c.strip("\n").split("\x1f") for c in log.stdout.split("\x1e") if c.strip()] if log and log.returncode == 0 else []
    shallow = sh(["git", "rev-parse", "--is-shallow-repository"], root)
    part = "（履歴の一部だけ）" if shallow and shallow.stdout.strip() == "true" else ""
    docs = [n for n in names if re.search(r"(^|/)(docs?|adr|decisions)/.+\.md$|(^|/)(ARCHITECTURE|DESIGN|CONTRIBUTING|CLAUDE|AGENTS|MODULE|[A-Z]+_FORMAT|SPEC)\.md$", n, re.I)]
    if commits:
        people = {c[0] for c in commits if not re.search(r"bot|claude|copilot|codex", c[0], re.I)}
        solo = len(people) <= 1
        put("D10", "hit" if solo and not docs else "pass",
            f"変更した人は（AI を除いて）{len(people)}人{part}、設計の説明は" + (f"{len(docs)}件（{some(docs, 3)}）" if docs else "README 以外に見つからない"))
        vague = [c[1] for c in commits if VAGUE.match(c[1].strip()) and not (len(c) > 2 and c[2].strip())]
        share = len(vague) / len(commits)
        put("D20", "hit" if len(vague) >= LIMITS["vague_min"] and share > LIMITS["vague_share"] else "pass",
            f"{len(commits)}件の変更{part}のうち{len(vague)}件（{share:.0%}）は、件名だけで理由がわからない" + (f"。例：{some(list(dict.fromkeys(vague)), 3)}" if vague else ""))
    else:
        put("D10", "unchecked", "git の履歴が読めない")
        put("D20", "unchecked", "git の履歴が読めない")

    # D11 版
    tags = sh(["git", "tag"], root)
    ntags = len(tags.stdout.split()) if tags and tags.returncode == 0 else 0
    chg = [n for n in names if re.match(r"(changelog|changes|history|releases?)[^/]*$", n, re.I)]
    put("D11", "pass" if chg or ntags else "hit", f"変更履歴 {some(chg) or 'なし'}、タグ {ntags}件" + (f"、package.json の版 {pkg['version']}" if pkg.get("version") else ""))

    # D13 ライセンス
    lic = [n for n in names if re.match(r"(licen[cs]e|copying)[^/]*$", n, re.I)]
    declared = pkg.get("license")
    if lic:
        put("D13", "pass", f"{some(lic)}" + (f"、package.json は {declared}" if declared else ""))
    elif str(declared).upper() == "UNLICENSED" or pkg.get("private") is True and not declared:
        put("D13", "pass", "公開しない設定（UNLICENSED / private）")
    else:
        put("D13", "hit", "LICENSE ファイルがない" + (f"のに、package.json には {declared} と書いてある" if declared else ""))

    # D15 外部通信（読み込み・送信に使う書き方だけ。リンク先は数えない）
    ui = [n for n in names if Path(n).suffix in CODE | {".html", ".css"} and texts[n] and n not in tests]
    use = re.compile(r"""(?:fetch\s*\(|axios[.\w]*\(|new WebSocket\s*\(|sendBeacon\s*\(|importScripts\s*\(|@import\s+(?:url\()?|url\(|<script[^>]+src=|<link[^>]+href=|<img[^>]+src=|<iframe[^>]+src=|requests\.\w+\(|urlopen\(|URL\(string:|baseUrl\(|Uri\.parse\()\s*["'`]?((?:https?|wss?)://([\w.-]+))""", re.I)
    hosts: dict[str, str] = {}
    for n in ui:
        for m in use.finditer(texts[n]):
            if re.match(r"<link[^>]+rel=[\"'](canonical|alternate)", m.group(0), re.I) or HOST_SKIP.match(m.group(2)):
                continue
            hosts.setdefault(m.group(2), f"{n}:{line(texts[n], m.start())}")
    said = re.compile(r"プライバシ|privacy|個人情報|外部(への)?(送信|通信)|Datenschutz", re.I)
    told = [n for n in names if texts[n] and Path(n).suffix in CODE | {".html", ".md"} and said.search(texts[n]) and n not in tests]
    if hosts:
        put("D15", "pass" if told else "hit", f"外部の{len(hosts)}か所を読み込む：{some([f'{h}（{w}）' for h, w in hosts.items()])}。" + (f"説明らしい文：{some(told, 3)}" if told else "通信についての説明は見つからない"))
    else:
        put("D15", "pass", "コードの中に、外部を読み込む書き方は見つからない")

    # D16 危ない書き方
    risky = grep([n for n in src + [n for n in names if n.endswith(".html")] if texts[n]], RISKY)
    inner = [n for n in src if re.search(r"\.innerHTML\s*[+]?=(?!=)|insertAdjacentHTML", texts[n])]
    if risky:
        put("D16", "hit", f"要確認{len(risky)}か所：{some(risky)}", risky)
    elif inner:  # 値の出どころは機械では決められない。問題とも合格とも言わない
        put("D16", "unchecked", f"innerHTML などで画面を書き換えるファイルが{len(inner)}件：{some(inner)}。利用者の入力や保存データが、無害化されずに入らないかを手で確かめる", inner)
    else:
        put("D16", "pass", "決まった形の危ない書き方は見つからない")

    # D17 黙って捨てる
    sw = grep(src, {"理由なし": "|".join(SWALLOW)})
    put("D17", "hit" if sw else "pass", f"理由を書かずにエラーを捨てる所が{len(sw)}か所：{some(sw)}" if sw else "理由なしに捨てる書き方は見つからない", sw)

    # D22 ヘッダー
    if any(n.endswith(".html") for n in names):
        hdr = [n for n in names if Path(n).name in {"_headers", "vercel.json", "netlify.toml", "nginx.conf", "firebase.json", ".htaccess"} and re.search(r"Content-Security-Policy|X-Frame-Options|X-Content-Type-Options|frame-ancestors", texts[n], re.I)]
        meta = [n for n in names if n.endswith(".html") and re.search(r"http-equiv=[\"']Content-Security-Policy", texts[n], re.I)]
        put("D22", "pass" if hdr or meta else "hit", f"設定あり：{some(hdr + meta)}" if hdr or meta else "リポジトリの中に安全設定のヘッダーが見つからない（公開先の画面だけの設定は見えない）")

    # D24 実行環境の版
    put("D24", *lifecycle(names, texts, pkg, today))

    # D25 使っていない部品
    deps = [(d, Path(n).parent) for n, p in pkgs.items() for d in p.get("dependencies", {})]
    body = "\n".join(t for n, t in texts.items() if Path(n).name not in {"package.json", "package-lock.json"} and not n.endswith((".lock", ".md")))
    idle = [d for d, _ in deps if d not in body and not any(d in str(v) for p in pkgs.values() for v in p.get("scripts", {}).values())]
    if deps:
        put("D25", "hit" if idle else "pass", f"コードに名前が出てこない部品：{some(idle)}" if idle else f"package.json の{len(deps)}件は、すべてコードに出てくる", idle)
    else:
        put("D25", "na" if not reqs else "unchecked", "公開版に入る部品が package.json にない" if not reqs else "Python の部品は、名前と読み込み名が違うことがあるので手で見る")

    # D26 自動検査
    lint = [n for n in names if re.search(r"(^|/)(\.?eslint[^/]*|biome\.jsonc?|tsconfig[^/]*\.json|ruff\.toml|\.?mypy\.ini|\.flake8|\.pylintrc|\.?oxlint[^/]*|golangci[^/]*|swiftlint\.ya?ml|detekt[^/]*\.ya?ml|analysis_options\.yaml|\.editorconfig)$", n) and not n.endswith((".js.map",))]
    lint += [n for n in names if n.endswith("pyproject.toml") and re.search(r"\[tool\.(ruff|mypy|pylint|pyright)", texts[n])]
    put("D26", "pass" if lint else "hit", f"設定あり：{some(lint)}" if lint else "書き方や型を調べる道具の設定がない")

    # D45 通しのテスト
    e2e = [n for n in names if texts[n] and (n in tests or re.search(r"UITests?/|androidTest/", n) or n.endswith((".yml", ".yaml", "package.json"))) and re.search(r"playwright|cypress|puppeteer|selenium|webdriver|testcafe|detox|maestro|XCUIApplication|espresso|integration_test|pytest-qt|qtbot", texts[n], re.I)]
    put("D45", "pass" if e2e else "hit", f"画面を操作するテスト：{some(e2e, 3)}" if e2e else "画面を操作するテストが見つからない")

    # D47 端末の権限（Apple の説明文のキー／Android の宣言と、使っている所の名前）
    plist = [n for n in names if n.endswith("Info.plist") or Path(n).name in {"project.pbxproj", "app.json"}]
    manifest = [n for n in names if n.endswith("AndroidManifest.xml") and "/build/" not in n]
    api = {"カメラ": ("NSCameraUsageDescription", r"AVCaptureDevice|AVCaptureSession", "CAMERA", r"CameraX|camera2|ProcessCameraProvider|ACTION_IMAGE_CAPTURE|hardware\.Camera"),
           "位置": ("NSLocationWhenInUseUsageDescription", r"CLLocationManager", "ACCESS_(?:FINE|COARSE)_LOCATION", r"FusedLocation|LocationManager"),
           "マイク": ("NSMicrophoneUsageDescription", r"AVAudioRecorder|requestRecordPermission", "RECORD_AUDIO", r"MediaRecorder|AudioRecord|SpeechRecognizer"),
           "連絡先": ("NSContactsUsageDescription", r"CNContactStore", "READ_CONTACTS", r"ContactsContract")}
    swift = "\n".join(texts[n] for n in src if n.endswith((".swift", ".m")))
    kotlin = "\n".join(texts[n] for n in src if n.endswith((".kt", ".java")))
    perm = []
    for label, (key, used, decl, use2) in api.items():
        pt = "\n".join(texts[n] for n in plist)
        said_why = re.search(key + r"\W*(?:</key>\s*<string>([^<]*)|[\"']?\s*[:=]\s*[\"']([^\"']*))", pt)
        why = (said_why.group(1) or said_why.group(2) or "").strip() if said_why else None
        if swift and re.search(used, swift) and why is None:
            perm.append(f"{label}：使っているのに {key} の説明がない")
        elif why is not None and (len(why) < 8 or re.search(r"TODO|test|テスト|仮", why, re.I)):
            perm.append(f"{label}：理由の説明が短すぎる、または仮のまま（「{why}」）")
        if re.search(decl, "\n".join(texts[n] for n in manifest)) and not re.search(use2, kotlin):
            perm.append(f"{label}：AndroidManifest で求めているが、使う所が見つからない")
    if plist or manifest:
        put("D47", "hit" if perm else "pass", some(perm) if perm else "カメラ・位置・マイク・連絡先について、説明と使う所の食い違いは見つからない", perm)
    else:
        put("D47", "unchecked", "Info.plist も AndroidManifest.xml も見つからない")

    # D49・D50 デスクトップの配り方
    pack = [n for n in names if re.search(r"(^|/)(electron-builder\.[^/]+|forge\.config\.[^/]+|tauri\.conf\.json|[^/]+\.spec|[^/]+\.iss|[^/]+\.wxs|Package\.appxmanifest)$", n)]
    pack += [n for n, p in pkgs.items() if re.search(r"electron-builder|electron-forge", json.dumps(p))]
    setup = "\n".join(texts[n] for n in names if texts[n] and (n in pack or n.endswith((".yml", ".yaml", ".sh", ".ps1", ".bat", ".toml", "package.json"))))
    help_text = "\n".join(texts[n] for n in names if n.endswith(".md"))
    if not pack:
        put("D49", "unchecked", "配るための設定（electron-builder・Tauri・PyInstaller など）が見つからない。配り方を聞く")
    elif re.search(r"signtool|codesign|notariz|notarytool|artifact-signing|trusted-signing|azureSignOptions|CSC_LINK|certificate(?:SubjectName|Thumbprint|File)|signingIdentity|SignTool\s*=", setup, re.I):
        put("D49", "pass", "署名の設定がある")
    elif re.search(r"SmartScreen|Gatekeeper|発行元|開発元を(確認|検証)|PC が保護|unidentified developer", help_text, re.I):
        put("D49", "pass", "署名の設定はないが、警告と開き方の説明がある")
    else:
        put("D49", "hit", f"{some(pack, 3)} で配る形を作っているが、署名の設定も、警告の説明も見つからない")
    upd = [n for n in names if texts[n] and not n.endswith(".md") and re.search(r"autoUpdater|electron-updater|update-electron-app|plugin-updater|SUFeedURL|SPUUpdater|Squirrel|releases/latest|\.appinstaller", texts[n])]
    upd += [n for n in names if re.search(r"(^|/)winget/|\.installer\.yaml$|(^|/)Casks/", n)]
    put("D50", *(("pass", f"更新を知らせる、または届ける仕組みらしいもの：{some(upd, 3)}") if upd else ("hit", "新しい版を知らせる処理も、更新を任せる先も見つからない") if pack else ("unchecked", "配り方の設定が見つからないので、更新の届け方を聞く")))

    # D27 重い素材
    web = any(n.endswith(".html") for n in names)
    asset = re.compile(r"\.(png|jpe?g|gif|webp|avif|svg|mp4|webm|mp3|wav|woff2?|ttf|otf|glb|gltf)$", re.I)
    shipped = [n for n in names if asset.search(n) and not re.match(r"(docs?|tools?|tests?|scripts|design|screenshots?|blender|examples?)/", n)]
    heavy = sorted(((round((root / n).stat().st_size / 1024), n) for n in shipped if (root / n).stat().st_size > LIMITS["asset_kb"] * 1024), reverse=True)
    if not web:
        put("D27", "na", "画面（HTML）がない")
    else:
        put("D27", "hit" if heavy else "pass", (f"{LIMITS['asset_kb']}KB 超：" + some([f"{n}（{k}KB）" for k, n in heavy])) if heavy else f"{LIMITS['asset_kb']}KB を超える素材はない（{len(shipped)}件、合計{round(sum((root / n).stat().st_size for n in shipped) / 1024)}KB）", [n for _, n in heavy])

    # D29 画面の土台
    html = [n for n in names if n.endswith(".html") and re.search(r"<html|<body|<main", texts[n], re.I)]
    css = [n for n in names if texts[n] and (n.endswith((".css", ".scss")) or n in html)]
    if not html:
        put("D29", "na", "画面（HTML）がない")
    else:
        base = [f"{n}（lang がない）" for n in html if re.search(r"<html(?![^>]*\blang=)", texts[n], re.I)]
        base += [f"{n}（拡大を禁止している）" for n in html if re.search(r"user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*1(\.0)?\b", texts[n], re.I)]
        base += [f"{n}:{line(texts[n], m.start())}（画像の説明 alt がない）" for n in html for m in re.finditer(r"<img(?![^>]*\balt\s*=)[^>]*>", texts[n], re.I)]
        all_css = "\n".join(texts[n] for n in css)
        if re.search(r"outline\s*:\s*(none|0)\b", all_css) and ":focus" not in all_css:
            base.append("焦点の枠を消していて、代わりの表示（:focus-visible）がない")
        if re.search(r"@keyframes", all_css) and "prefers-reduced-motion" not in "\n".join(texts[n] for n in names if Path(n).suffix in CODE | {".css", ".html", ".scss"}):
            base.append("動きがあるのに、動きを減らす設定（prefers-reduced-motion）を見ていない")
        put("D29", "hit" if base else "pass", some(base) if base else f"HTML {len(html)}件に、調べた5項目の不備は見つからない", base)

    # D32 色
    if not css:
        put("D32", "na", "見た目の定義（CSS）がない")
    else:
        raw = re.sub(r"--[\w-]+\s*:[^;}]+", "", "\n".join(texts[n] for n in css))
        colors = {c.lower() for c in re.findall(r"(?<![\w&/])#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b(?=[^{}]*[;}])", raw)}
        put("D32", "hit" if len(colors) > LIMITS["colors"] else "pass", f"名前を付けずに直書きした色が{len(colors)}色（目安は{LIMITS['colors']}色まで）")

    # D35 待つ時間の上限
    calls, slow = 0, []
    for n in src:
        for m in re.finditer(r"\b(requests\.(?:get|post|put|patch|delete|request)|(?:urllib\.request\.)?urlopen|httpx\.(?:get|post|put|delete)|(?<![.\w])fetch|axios(?:\.\w+)?)\s*(?=\()", texts[n]):
            js = m.group(1) in ("fetch",) or m.group(1).startswith("axios")
            if (n.endswith(".py") and js) or (not n.endswith(".py") and not js) or re.search(r"(def|function|async)\s+$", texts[n][max(0, m.start() - 12):m.start()]):
                continue
            if js and re.match(r"\(\s*[\"'`]\.{0,2}/", texts[n][m.end():m.end() + 12]):
                continue  # 自分のサーバーの中への問い合わせ
            calls += 1
            if not re.search(r"timeout|signal|AbortSignal", call_text(texts[n], m.end())):
                slow.append(f"{n}:{line(texts[n], m.start())}")
    if calls:
        put("D35", "hit" if slow else "pass", f"{calls}か所のうち{len(slow)}か所に、時間の上限が見えない：{some(slow)}" if slow else f"{calls}か所すべてに上限がある", slow)
    else:
        put("D35", "na", "外へ問い合わせる書き方が見つからない")

    # D36 データベースの変更手順
    db = [n for n in src + [n for n in names if n.endswith((".sql", ".prisma"))] if re.search(r"(?m)^\s*(?:import|from)\s+(?:sqlite3|psycopg2?|sqlalchemy|peewee)\b|(?:from|require\()\s*[\"'](?:better-sqlite3|sqlite3|mongoose|pg|mysql2?|typeorm|knex|drizzle-orm|@prisma/client)|CREATE TABLE\s+(?:IF NOT EXISTS\s+)?\w", texts[n])]
    mig = [n for n in names if re.search(r"(^|/)(migrations?|alembic)(/|\.)", n)] + [n for n in db if re.search(r"user_version|schema_version|ALTER TABLE", texts[n])]
    put("D36", *(("na", "データベースを使う書き方が見つからない") if not db else ("pass", f"形を変える処理がある：{some(mig, 3)}") if mig else ("hit", f"データベースを使う（{some(db, 3)}）が、形を変える手順が見つからない")))

    # D38 設定値の説明
    envs = set()
    for n in src:
        envs |= {a or b for a, b in re.findall(r"(?:process\.env|import\.meta\.env)\.([A-Z][A-Z0-9_]+)|os\.(?:environ(?:\.get\(|\[)|getenv\()\s*[\"']([A-Z][A-Z0-9_]+)", texts[n])}
    envs -= {"NODE_ENV", "MODE", "DEV", "PROD", "BASE_URL", "SSR", "HOME", "PATH", "APPDATA", "LOCALAPPDATA", "TEMP", "USERPROFILE", "PROGRAMFILES", "WINDIR", "SYSTEMROOT", "CI", "TMPDIR"}
    envs = {e for e in envs if not e.startswith("XDG_")}
    explained = "\n".join(t for n, t in texts.items() if n.endswith(".md") or re.search(r"\.env\.(example|sample|template)$", n))
    dark = sorted(e for e in envs if e not in explained)
    put("D38", *(("na", "外から渡す設定値は見つからない") if not envs else ("hit", f"説明のない設定値：{some(dark)}", dark) if dark else ("pass", f"{len(envs)}件すべてに説明がある")))

    # D40 自動実行の権限
    wf = [n for n in names if re.match(r"\.github/workflows/.+\.ya?ml$", n)]
    loose_wf = [f"{n}（permissions がない）" for n in wf if not re.search(r"^\s*permissions\s*:", texts[n], re.M)]
    loose_wf += [f"{n}:{line(texts[n], m.start())}（{m.group(1)}@{m.group(2)} が固定されていない）" for n in wf for m in re.finditer(r"uses:\s*([\w.-]+/[\w./-]+)@([\w./-]+)", texts[n]) if not re.match(r"(actions|github)/", m.group(1)) and not re.fullmatch(r"[0-9a-f]{40}", m.group(2))]
    loose_wf += [f"{n}（pull_request_target：外から来た変更を強い権限で動かしうる）" for n in wf if "pull_request_target" in texts[n]]
    put("D40", *(("na", "GitHub Actions の設定がない") if not wf else ("hit", some(loose_wf), loose_wf) if loose_wf else ("pass", f"{len(wf)}件すべてに permissions があり、第三者の部品は固定されている")))

    # D42 更新の知らせ
    bot = [n for n in names if re.search(r"(^|/)(\.github/dependabot\.ya?ml|renovate\.json5?|\.renovaterc(\.json)?)$", n)]
    put("D42", *(("pass", some(bot)) if bot else ("hit", "Dependabot や Renovate の設定ファイルがない（GitHub の画面だけの設定は見えない）") if pkgs or reqs or wf else ("na", "外部の部品を使っていない")))

    # D4・D5 脆弱性
    for c in ("D4", "D5"):
        put(c, "unchecked", "使っている部品の一覧を、公式の脆弱性情報と見比べる" if not (pkgs or reqs) else "--audit を付けて調べる" if not audit else "調べられる部品一覧がない、または問い合わせに失敗した")
    if audit:
        run_audit(root, names, put)

    head = sh(["git", "log", "-1", "--format=%h %cs"], root)
    dirty = sh(["git", "status", "--porcelain"], root)
    commit = (head.stdout.strip() if head and head.returncode == 0 else "") + ("（未保存の変更あり）" if dirty and dirty.stdout.strip() else "")
    return {"root": root.name, "commit": commit, "date": today.isoformat(), "audit": audit, "files": len(names), "code_files": len(src), "test_files": len(tests), "logic": logic, "limits": LIMITS, "facts": f}


def run_audit(root: Path, names: list[str], put) -> None:
    ship, dev, asked = [], [], []
    if "package-lock.json" in names and shutil.which("npm"):
        def ask(*extra):
            r = sh(["npm", "audit", "--package-lock-only", "--json", *extra], root, 180)
            try:
                d = json.loads(r.stdout) if r else {}
            except json.JSONDecodeError:
                return None
            return d.get("vulnerabilities") if "auditReportVersion" in d else None
        every, prod = ask(), ask("--omit=dev")
        if every is not None and prod is not None:
            asked.append("npm audit")
            ship += [f"{k}（{v['severity']}）" for k, v in prod.items()]
            dev += [f"{k}（{v['severity']}）" for k, v in every.items() if k not in prod]
    if shutil.which("pip-audit"):
        for n in names:
            if re.search(r"(^|/)requirements[^/]*\.txt$", n):
                r = sh(["pip-audit", "-r", n, "--format", "json", "--progress-spinner", "off"], root, 300)
                try:
                    deps = json.loads(r.stdout)["dependencies"] if r else None
                except (json.JSONDecodeError, KeyError):
                    deps = None
                if deps is not None:
                    asked.append(f"pip-audit {n}")
                    ship += [f"{d['name']}（{len(d['vulns'])}件）" for d in deps if d.get("vulns")]
    if asked:
        by = "・".join(asked)
        put("D4", "hit" if ship else "pass", f"{by}：" + (some(ship) if ship else "公開版に入る部品では0件"), ship)
        put("D5", "hit" if dev else "pass", f"{by}：" + (some(dev) if dev else "開発用の部品では0件"), dev)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("scan.json"))
    ap.add_argument("--logic", action="append", default=[], help="計算・判定のファイル（glob、複数可）")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--today", type=dt.date.fromisoformat, help="期限の計算に使う日（自己テスト用）")
    a = ap.parse_args()
    if not a.repo.is_dir():
        raise SystemExit(f"{a.repo}: フォルダがない")
    s = scan(a.repo.resolve(), a.logic, a.audit, a.today)
    a.out.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    n = [v["status"] for v in s["facts"].values()]
    print(f"{s['files']}ファイル：見つかった{n.count('hit')}、合格{n.count('pass')}、調べられず{n.count('unchecked')}、関係なし{n.count('na')} -> {a.out}")


if __name__ == "__main__":
    main()
