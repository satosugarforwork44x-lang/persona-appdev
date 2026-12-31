#!/usr/bin/env python3
"""リポジトリを読み、数えられる事実を集める（persona-appdev の「先に測る」部分）。

使い方:
    python3 scripts/scan_repo.py <リポジトリのフォルダ> -o scan.json [--logic "src/engine/*.js"] [--audit]

読むだけで、対象のファイルは変えない。対象のコードも実行しない。
--audit は npm audit / pip-audit を呼ぶ（部品名と版だけを問い合わせ先に送る。ネットワークが要る）。
鍵らしい文字列は、場所と種類だけを書き、値は書かない。
標準ライブラリだけで動く（git があれば履歴も読む）。

結果の status: hit=見つかった / pass=調べて見つからなかった / unchecked=調べられなかった
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import shutil
import subprocess
from pathlib import Path

LIMITS = {"file_lines": 600, "vague_share": 0.3, "vague_min": 5}  # すべて仮定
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


def scan(root: Path, logic_globs: list[str], audit: bool) -> dict:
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
    lock = [n for n in names if Path(n).name in {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock", "poetry.lock", "uv.lock", "Pipfile.lock", "Cargo.lock", "go.sum", "Gemfile.lock"}]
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
        has_run = bool(re.search(r"npm |yarn |pnpm |python3? |pip |cargo |go run|docker |make |npx ", rt))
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
    docs = [n for n in names if re.search(r"(^|/)(docs?|adr|decisions)/.+\.md$|(^|/)(ARCHITECTURE|DESIGN|CONTRIBUTING|CLAUDE|AGENTS|MODULE)\.md$", n, re.I)]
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
    use = re.compile(r"""(?:fetch\s*\(|axios[.\w]*\(|new WebSocket\s*\(|sendBeacon\s*\(|importScripts\s*\(|@import\s+(?:url\()?|url\(|<script[^>]+src=|<link[^>]+href=|<img[^>]+src=|<iframe[^>]+src=|requests\.\w+\(|urlopen\()\s*["'`]?((?:https?|wss?)://([\w.-]+))""", re.I)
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

    # D4・D5 脆弱性
    for c in ("D4", "D5"):
        put(c, "unchecked", "--audit を付けて調べる" if not audit else "調べられる部品一覧がない、または問い合わせに失敗した")
    if audit:
        run_audit(root, names, put)

    return {"root": root.name, "files": len(names), "code_files": len(src), "test_files": len(tests), "logic": logic, "limits": LIMITS, "facts": f}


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
    a = ap.parse_args()
    if not a.repo.is_dir():
        raise SystemExit(f"{a.repo}: フォルダがない")
    s = scan(a.repo.resolve(), a.logic, a.audit)
    a.out.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    n = [v["status"] for v in s["facts"].values()]
    print(f"{s['files']}ファイル：見つかった{n.count('hit')}、合格{n.count('pass')}、調べられず{n.count('unchecked')} -> {a.out}")


if __name__ == "__main__":
    main()
