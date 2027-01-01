# persona-appdev

[日本語](README.md) · **English** · [Deutsch](README.de.md)

A skill that reviews **app development** — code, tests, release and upkeep — with personas of the people involved. It measures the repository first, then asks who gets hurt and when, and orders the fixes. A short profile keeps company-grade rules away from small personal apps. Reports are written in Japanese.

Siblings: [persona-builder](https://github.com/satosugarforwork44x-lang/persona-builder), [persona-validation](https://github.com/satosugarforwork44x-lang/persona-validation), [persona-tech](https://github.com/satosugarforwork44x-lang/persona-tech), [persona-biz](https://github.com/satosugarforwork44x-lang/persona-biz).

## What it does

- 16 questions decide which of the 52 archetypes and which issues D1–D65 apply (`references/app_profile.md`, `references/roster.md`, `references/issues.md`).
- `scripts/scan_repo.py` measures the repository without running its code; `--audit` sends package names and versions to npm / PyPI services.
- Design, navigation and naming: 16 measurable signs of template looks, dead links, mixed wording; `--only design` limits the report to them. It never claims who made a page (`references/design_review.md`).
- `scripts/mutate_check.py` breaks a copy of the app on purpose and checks that its tests notice. It runs your test command: use it on repositories you trust.
- `scripts/plan.py` handles ideas without code: it lists what to decide first and gives no verdict (`references/concept.md`). For unfinished apps, `"stage": "building"` keeps only what is costly to change later.
- `scripts/review.py` ranks the issues and lists what was not checked, what a pass does not show, and what was decided for you (`references/verification.md`, `references/report.md`).

```bash
python3 scripts/review.py --questions
python3 scripts/scan_repo.py ../my-app -o scan.json --audit
python3 scripts/review.py profile.json scan.json -o REVIEW.md
bash examples/selftest.sh
```

Maintenance: `scripts/gen_docs.py`, `scripts/check_docs.py`, `scripts/build_skill.py`. Traps and sources: `references/pitfalls.md`, `references/bibliography.md`.

## Limits

Personas do not replace real users or specialists. The scan looks for fixed patterns; not finding something does not prove it is absent. Severity, weights and thresholds are assumptions. Secrets are searched in current files only, not in history.

MIT License
