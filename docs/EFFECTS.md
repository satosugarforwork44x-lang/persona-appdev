# Effects / 効果

Measured on 2027-01-01 with Python 3.13. Numbers change when the skill or the measured repositories change; rerun the commands below before quoting them.

2027-01-01 に測定。スキルや測った対象が変われば数字も変わるので、引用する前に下のコマンドで測り直してください。

## 1. Tokens: code vs. scan result / コード全体と測定結果

`scripts/scan_repo.py` was run on shallow clones of well-known open-source repositories. "Code" counts the characters of source and text files (`.py .js .ts .tsx .jsx .mjs .vue .html .css .json .md .rst .txt .toml .yml .yaml`, excluding `.git`, `node_modules`, `dist`, `build`). Tokens are estimated at about 4 characters per token.

| Repository | Files | Code (chars) | Scan result (chars) | Ratio | Scan time | Same result twice |
|---|---:|---:|---:|---:|---:|---|
| psf/requests | 83 | 611,064 | 5,783 | 0.95% | 1 s | yes |
| expressjs/express | 185 | 754,932 | 4,419 | 0.59% | 1 s | yes |
| pallets/flask | 215 | 1,154,268 | 5,594 | 0.48% | 1 s | yes |
| vuejs/core | 648 | 6,196,991 | 8,802 | 0.14% | 1 s | yes |
| fastapi/fastapi | 3,060 | 15,361,366 | 9,607 | 0.06% | 3 s | yes |
| django/django | 4,300 | 28,889,294 | 18,834 | 0.07% | 8 s | yes |

- Code grows 47× from requests to Django; the scan result grows about 4×.
- Django: about 7.2M tokens of code vs about 4.7K tokens of scan result. Claude still reads `SKILL.md` and opens the files it needs to confirm a finding, so a whole session costs more than the scan alone.
- コードは requests から Django で 47 倍、測定結果は約 4 倍。会話全体では、`SKILL.md` の読み込みと確認のために開くファイルの分が加わる。

## 2. Who is seated / 座る人

`scripts/review.py` with two profiles on the same scan:

| Profile | Seated personas (of 52) |
|---|---:|
| `{"lifetime": "throwaway", "scale": "solo", "exposure": "private", "platform": ["cli"]}` | 2 |
| `examples/profile.example.json` (solo, public web app, maintained, mostly AI-written) | 34 |

## 3. Seeded defects / 欠点を入れた架空アプリ

`bash examples/selftest.sh` builds a fictional app with seeded defects (`examples/make_demo.py`). The bad version hits the expected 25 codes; the fixed version hits none. These are known defects, so this shows that the checks work, not that real apps will have zero misses.

## Reproduce / 再現

```bash
git clone --depth 1 https://github.com/django/django /tmp/django
python3 scripts/scan_repo.py /tmp/django -o scan1.json
python3 scripts/scan_repo.py /tmp/django -o scan2.json
cmp scan1.json scan2.json && wc -c scan1.json
bash examples/selftest.sh
```
