# persona-appdev

[日本語](README.md) · **English** · [Deutsch](README.de.md)

A Claude skill that reviews **app development** — code, release and upkeep — with personas of the people involved. It measures the repository first, then asks who gets hurt and when, and orders the fixes. It starts with questions about the app, so that company-grade rules are not applied to a small personal one.

**Language:** You do not need Japanese to use this skill. Claude answers in your language, and the scripts write reports in English, German or Japanese (`--lang en`, `de`, `ja`). Only the files Claude reads itself (`SKILL.md` and `references/`) and the scripts' `--help` are in Japanese.

**Sibling skills** (this one looks at the code and at running the app after release; use these for the rest)

- [persona-builder](https://github.com/satosugarforwork44x-lang/persona-builder): decide who the app is for. Builds user personas from your research
- [persona-validation](https://github.com/satosugarforwork44x-lang/persona-validation): try an app, game or quiz for the general public before release. Many simulated users show where people get lost or give up
- [persona-tech](https://github.com/satosugarforwork44x-lang/persona-tech): find and rank what is hard to use in tools engineers use at work (calculation, measurement, analysis)
- [persona-biz](https://github.com/satosugarforwork44x-lang/persona-biz): check whether a business plan, quote or investment holds up

## What you get

- **Many viewpoints**: 52 personas in 9 groups; only those who fit your app are seated — 2 for a throwaway tool just for you, 34 for a public personal web app (the bundled example profile)
- **Fewer tokens**: a script measures the repository first, so the code is not read in full. Django: about 7.2M tokens of code, about 4.7K tokens of scan results (about 1/1500)
- **Repeatable**: the same code gives the same scan, every time (checked twice on 6 well-known open-source repositories), so you can compare before and after. The bundled demo app with 25 seeded defects: 25 found, 0 false alarms on the fixed version

How this was measured: [docs/EFFECTS.md](docs/EFFECTS.md) (measured 2027-01-01)

## What it does

| Step | Content |
|---|---|
| Ask about the app | 16 questions decide which issues and which people apply |
| Measure | Nine stages: technology choice, front end, navigation, look and names, back end, tests, release, upkeep, rights and safety. It only reads; it does not run the app's code |
| Break it on purpose | Makes a copy of the app calculate wrongly and checks whether the tests notice |
| Rank | Orders issues D1–D65 by the weights of 52 archetypes |
| Report honestly | A short and a detailed report, with what was not checked, what a pass does not show, and what was decided for you |

## By stage

| Stage | What happens | Output |
|---|---|---|
| Idea (no code yet) | Picks what to decide first. No pass or fail | `PLAN.md` |
| Unfinished | Only what becomes expensive if left for later | `REVIEW.md` (reduced) |
| Finished or released | Measures and orders the fixes | `REVIEW.md` and details |

## Install in Claude

```bash
git clone https://github.com/satosugarforwork44x-lang/persona-appdev
cd persona-appdev
python3 scripts/build_skill.py          # checks SKILL.md and writes dist/persona-appdev.skill
```

- **Claude (app)**: add `dist/persona-appdev.skill` as a skill, where your organisation allows uploads. The file is a zip. For the steps on screen, see the [official help](https://support.claude.com/en/articles/12512180-use-skills-in-claude).
- **Claude Code**: unzip it and put the `persona-appdev/` folder in `~/.claude/skills/` (personal) or a project's `.claude/skills/`.

## What to ask

- "Help me sort out this app idea. What do I have to decide first?"
- "Review this repository before I release it, and tell me what to fix first."
- "Look only at screens, navigation and names. Point out anything that looks AI-generated."

It first asks who uses the app, which stage it is in, and so on. "I don't know" is a valid answer.

## Scripts only

Python 3.11 or later, no extra packages. `--lang en` gives English reports; without it they are in Japanese.

```bash
# Idea (no code yet)
python3 scripts/plan.py --template -o idea.json              # write the form
python3 scripts/review.py --questions --lang en   # read the questions, then write profile.json
python3 scripts/plan.py profile.json idea.json -o PLAN.md --lang en   # review the idea

# Unfinished or finished
python3 scripts/scan_repo.py ../my-app -o scan.json --audit --lang en   # measure (--audit sends package names to outside services)
python3 scripts/mutate_check.py ../my-app mutations.json -o mutate.json --lang en   # if there are tests; this runs them
python3 scripts/review.py profile.json scan.json --mutate mutate.json -o REVIEW.md --lang en   # leave out --mutate if there are none
python3 scripts/review.py profile.json scan.json --only design -o DESIGN.md --lang en   # screens, navigation, look and names only

bash examples/selftest.sh                                    # self-test of this skill
```

Run `mutate_check.py` only on repositories you trust, because it runs their test command.

## Contents

| Path | Content |
|---|---|
| `docs/EFFECTS.md` | How the effects were measured, and the results |
| `SKILL.md` | Procedure and rules for Claude |
| `data/issues.json`, `data/roster.json`, `data/profile.json` | Source data: issues, archetypes, questions |
| `data/eol.json` | Support end dates of runtimes, with the date they were checked |
| `docs/decisions.md` | Why the skill is built this way |
| `references/app_profile.md` | Questions asked first |
| `references/issues.md` | Issues, fixes and who is hurt |
| `references/roster.md` | The archetypes |
| `references/design_review.md` | How to judge screens, navigation and names, and how to count template (AI-typical) looks |
| `references/verification.md` | How to check the review itself |
| `references/report.md` | Report template |
| `references/pitfalls.md` | Known traps |
| `references/bibliography.md` | Literature and assumptions |
| `scripts/plan.py`, `data/concept.json`, `references/concept.md` | Reviewing an idea, and its questions |
| `scripts/scan_repo.py` | Measure |
| `scripts/mutate_check.py` | Break a copy on purpose |
| `scripts/review.py` | Rank and report |
| `scripts/lang.py`, `data/lang/` | English and German reports, and their translations |
| `scripts/gen_docs.py`, `scripts/check_docs.py` | Regenerate the documents, find mismatches |
| `scripts/build_skill.py` | Build the `.skill` file |
| `examples/solo_developers.personas.json` | Personas of solo developers who use this skill (persona-builder format, mostly assumptions) |
| `examples/selftest.sh`, `examples/check_lang.py` | Self-test on invented apps, check for missing translations |

## Limits

- Personas do not replace real users or specialists.
- The scan looks for fixed patterns; not finding something does not prove it is absent. Final decisions on security and law need dedicated tools and specialists.
- It counts signs of template looks. It never claims who, or which AI, made a page.
- Severity, weights and thresholds are assumptions. Secrets are searched in current files only, not in the history.

MIT License
