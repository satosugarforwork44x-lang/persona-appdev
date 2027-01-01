# persona-appdev

[日本語](README.md) · [English](README.en.md) · **Deutsch**

Ein Skill, der **App-Entwicklung** — Code, Tests, Veröffentlichung und Pflege — mit Personas der Beteiligten prüft. Zuerst wird das Repository gemessen, dann gefragt, wen ein Problem wann trifft, und daraus die Reihenfolge der Korrekturen abgeleitet. Ein kurzes Profil verhindert, dass Firmenmaßstäbe an kleine private Apps angelegt werden. Berichte erscheinen auf Japanisch.

Verwandte Skills: [persona-builder](https://github.com/satosugarforwork44x-lang/persona-builder), [persona-validation](https://github.com/satosugarforwork44x-lang/persona-validation), [persona-tech](https://github.com/satosugarforwork44x-lang/persona-tech), [persona-biz](https://github.com/satosugarforwork44x-lang/persona-biz).

## Was er tut

- 16 Fragen entscheiden, welche der 52 Archetypen und welche Befunde D1–D65 gelten (`references/app_profile.md`, `references/roster.md`, `references/issues.md`).
- `scripts/scan_repo.py` misst das Repository, ohne dessen Code auszuführen; `--audit` sendet Paketnamen und Versionen an npm- bzw. PyPI-Dienste.
- Gestaltung, Navigation und Namen: 16 messbare Merkmale von Vorlagen-Optik, tote Links, uneinheitliche Begriffe; `--only design` beschränkt den Bericht darauf. Wer eine Seite gemacht hat, wird nie behauptet (`references/design_review.md`).
- `scripts/mutate_check.py` verfälscht eine Kopie der App absichtlich und prüft, ob die Tests es bemerken. Der Testbefehl wird ausgeführt: nur bei vertrauenswürdigen Repositories verwenden.
- `scripts/plan.py` behandelt Ideen ohne Code: Es nennt, was zuerst zu entscheiden ist, ohne Urteil (`references/concept.md`). Bei unfertigen Apps behält `"stage": "building"` nur, was später teuer zu ändern ist.
- `scripts/review.py` ordnet die Befunde und nennt, was nicht geprüft wurde, was ein bestandener Punkt nicht zeigt und was stellvertretend entschieden wurde (`references/verification.md`, `references/report.md`).

```bash
python3 scripts/review.py --questions
python3 scripts/scan_repo.py ../my-app -o scan.json --audit
python3 scripts/review.py profile.json scan.json -o REVIEW.md
bash examples/selftest.sh
```

Pflege: `scripts/gen_docs.py`, `scripts/check_docs.py`, `scripts/build_skill.py`. Fallstricke und Quellen: `references/pitfalls.md`, `references/bibliography.md`.

## Grenzen

Personas ersetzen weder echte Nutzer noch Fachleute. Der Scan sucht feste Muster; ein fehlender Fund ist kein Beweis. Schweregrad, Gewichte und Schwellen sind Annahmen. Geheimnisse werden nur in aktuellen Dateien gesucht, nicht in der Historie.

MIT License
