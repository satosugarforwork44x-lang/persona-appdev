# persona-appdev

[日本語](README.md) · **English** · [Deutsch](README.de.md)

A Claude skill that reviews **app development** — code, release and upkeep — with personas of the people involved. It measures the repository first, then asks who gets hurt and when, and orders the fixes. It starts with questions about the app, so that company-grade rules are not applied to a small personal one.

**Language:** Claude answers in your language. The instructions (`SKILL.md`), the references and the reports written by the scripts are in Japanese.

Siblings: [persona-builder](https://github.com/satosugarforwork44x-lang/persona-builder) (makes personas), [persona-validation](https://github.com/satosugarforwork44x-lang/persona-validation) (consumer screens), [persona-tech](https://github.com/satosugarforwork44x-lang/persona-tech) (technical tools), [persona-biz](https://github.com/satosugarforwork44x-lang/persona-biz) (business cases).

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

Python 3.11 or later, no extra packages.

```bash
# Idea (no code yet)
python3 scripts/plan.py --template -o idea.json              # write the form
python3 scripts/review.py --questions                        # read the questions, then write profile.json
python3 scripts/plan.py profile.json idea.json -o PLAN.md    # review the idea

# Unfinished or finished
python3 scripts/scan_repo.py ../my-app -o scan.json --audit  # measure (--audit sends package names to outside services)
python3 scripts/mutate_check.py ../my-app mutations.json -o mutate.json       # if there are tests; this runs them
python3 scripts/review.py profile.json scan.json --mutate mutate.json -o REVIEW.md   # leave out --mutate if there are none
python3 scripts/review.py profile.json scan.json --only design -o DESIGN.md   # screens, navigation, look and names only

bash examples/selftest.sh                                    # self-test of this skill
```

Run `mutate_check.py` only on repositories you trust, because it runs their test command.

## Contents

| Path | Content |
|---|---|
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
| `scripts/gen_docs.py`, `scripts/check_docs.py` | Regenerate the documents, find mismatches |
| `scripts/build_skill.py` | Build the `.skill` file |
| `examples/solo_developers.personas.json` | Personas of solo developers who use this skill (persona-builder format, mostly assumptions) |
| `examples/selftest.sh` | Self-test on an invented app |

## Limits

- Personas do not replace real users or specialists.
- The scan looks for fixed patterns; not finding something does not prove it is absent. Final decisions on security and law need dedicated tools and specialists.
- It counts signs of template looks. It never claims who, or which AI, made a page.
- Severity, weights and thresholds are assumptions. Secrets are searched in current files only, not in the history.

MIT License
