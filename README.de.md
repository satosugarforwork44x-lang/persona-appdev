# persona-appdev

[日本語](README.md) · [English](README.en.md) · **Deutsch**

Ein Claude-Skill, der **App-Entwicklung** – Code, Veröffentlichung und Pflege – mit Personas der beteiligten Menschen prüft. Er misst zuerst das Repository, fragt dann, wem was wann schadet, und ordnet die Korrekturen. Am Anfang stehen Fragen zur App, damit für eine kleine private App keine Konzernregeln gelten.

**Sprache:** Japanischkenntnisse sind nicht nötig. Claude antwortet in Ihrer Sprache, und die Skripte schreiben Berichte auf Deutsch, Englisch oder Japanisch (`--lang de`, `en`, `ja`). Nur die Dateien, die Claude selbst liest (`SKILL.md` und `references/`), und die `--help`-Texte der Skripte sind auf Japanisch.

**Verwandte Skills** (dieser prüft den Code und den Betrieb nach der Veröffentlichung, die folgenden den Rest)

- [persona-builder](https://github.com/satosugarforwork44x-lang/persona-builder): klären, für wen die App ist. Erstellt Personas der Nutzer aus Ihren Untersuchungen
- [persona-validation](https://github.com/satosugarforwork44x-lang/persona-validation): Apps, Spiele oder Tests für die Allgemeinheit vor der Veröffentlichung ausprobieren. Viele simulierte Nutzer zeigen, wo Menschen sich verirren oder aufgeben
- [persona-tech](https://github.com/satosugarforwork44x-lang/persona-tech): findet und ordnet, was an Werkzeugen für Ingenieure (Berechnung, Messung, Analyse) schwer zu bedienen ist
- [persona-biz](https://github.com/satosugarforwork44x-lang/persona-biz): prüft, ob ein Geschäftsplan, ein Angebot oder eine Investition trägt

## Was es bringt

- **Viele Blickwinkel**: 52 Personas in 9 Gruppen; nur die, die zur App passen, werden eingesetzt – 2 für ein Wegwerf-Werkzeug nur für dich, 34 für eine öffentliche private Web-App (mitgeliefertes Beispielprofil)
- **Weniger Tokens**: Ein Skript misst das Repository zuerst, der Code wird nicht vollständig gelesen. Django: rund 7,2 Mio. Tokens Code, rund 4.700 Tokens Messergebnis (etwa 1/1500)
- **Wiederholbar**: Gleicher Code, gleiche Messung (zweimal geprüft an 6 bekannten Open-Source-Repositories), also ist ein Vorher-Nachher-Vergleich möglich. Mitgelieferte Demo-App mit 25 eingebauten Mängeln: 25 gefunden, 0 Fehlalarme in der korrigierten Fassung

Wie gemessen wurde: [docs/EFFECTS.md](docs/EFFECTS.md) (gemessen am 2027-01-01)

## Was er macht

| Schritt | Inhalt |
|---|---|
| Nach der App fragen | 16 Fragen legen fest, welche Befunde und welche Personen gelten |
| Messen | Neun Stufen: Technikwahl, Frontend, Navigation, Aussehen und Namen, Backend, Tests, Veröffentlichung, Pflege, Rechte und Sicherheit. Es wird nur gelesen; der Code der App wird nicht ausgeführt |
| Absichtlich beschädigen | Lässt eine Kopie der App falsch rechnen und prüft, ob die Tests es merken |
| Ordnen | Sortiert die Befunde D1–D65 nach den Gewichten von 52 Archetypen |
| Ehrlich berichten | Ein kurzer und ein ausführlicher Bericht: was nicht geprüft wurde, was ein „bestanden“ nicht zeigt und was für Sie entschieden wurde |

## Nach Entwicklungsstand

| Stand | Was geschieht | Ergebnis |
|---|---|---|
| Idee (noch kein Code) | Zeigt, was zuerst zu entscheiden ist. Kein Bestanden oder Durchgefallen | `PLAN.md` |
| Unfertig | Nur, was später teuer zu ändern ist | `REVIEW.md` (gekürzt) |
| Fertig oder veröffentlicht | Misst und ordnet die Korrekturen | `REVIEW.md` und Details |

## In Claude installieren

```bash
git clone https://github.com/satosugarforwork44x-lang/persona-appdev
cd persona-appdev
python3 scripts/build_skill.py          # prüft SKILL.md und schreibt dist/persona-appdev.skill
```

- **Claude (App)**: `dist/persona-appdev.skill` als Skill hinzufügen, sofern Ihre Organisation Uploads erlaubt. Die Datei ist ein ZIP-Archiv. Die Schritte in der App beschreibt die [offizielle Hilfe](https://support.claude.com/en/articles/12512180-use-skills-in-claude) (englisch).
- **Claude Code**: entpacken und den Ordner `persona-appdev/` nach `~/.claude/skills/` (persönlich) oder in `.claude/skills/` eines Projekts legen.

## So können Sie fragen

- „Hilf mir, diese App-Idee zu ordnen. Was muss ich zuerst entscheiden?“
- „Prüfe dieses Repository vor der Veröffentlichung und sag mir, was ich zuerst korrigieren soll.“
- „Sieh dir nur Oberfläche, Navigation und Namen an. Was wirkt wie von einer KI gemacht?“

Zuerst werden Sie gefragt, wer die App nutzt, wie weit sie ist und so weiter. „Weiß ich nicht“ ist eine gültige Antwort.

## Nur die Skripte

Python 3.11 oder neuer, keine weiteren Pakete. Mit `--lang de` sind die Berichte auf Deutsch, ohne Angabe auf Japanisch.

```bash
# Idee (noch kein Code)
python3 scripts/plan.py --template -o idea.json              # Formular schreiben
python3 scripts/review.py --questions --lang de   # Fragen lesen, dann profile.json schreiben
python3 scripts/plan.py profile.json idea.json -o PLAN.md --lang de   # Idee prüfen

# Unfertig oder fertig
python3 scripts/scan_repo.py ../my-app -o scan.json --audit --lang de   # messen (--audit sendet Paketnamen an externe Dienste)
python3 scripts/mutate_check.py ../my-app mutations.json -o mutate.json --lang de   # falls es Tests gibt; führt sie aus
python3 scripts/review.py profile.json scan.json --mutate mutate.json -o REVIEW.md --lang de   # ohne Tests --mutate weglassen
python3 scripts/review.py profile.json scan.json --only design -o DESIGN.md --lang de   # nur Oberfläche, Navigation, Aussehen und Namen

bash examples/selftest.sh                                    # Selbsttest dieses Skills
```

`mutate_check.py` nur bei vertrauenswürdigen Repositories verwenden, denn es führt deren Testbefehl aus.

## Inhalt

| Pfad | Inhalt |
|---|---|
| `docs/EFFECTS.md` | Wie die Wirkung gemessen wurde, und die Ergebnisse |
| `SKILL.md` | Ablauf und Regeln für Claude |
| `data/issues.json`, `data/roster.json`, `data/profile.json` | Quelldaten: Befunde, Archetypen, Fragen |
| `data/eol.json` | Support-Ende der Laufzeitumgebungen mit Prüfdatum |
| `docs/decisions.md` | Warum der Skill so gebaut ist |
| `references/app_profile.md` | Fragen zu Beginn |
| `references/issues.md` | Befunde, Korrekturen und wer betroffen ist |
| `references/roster.md` | Die Archetypen |
| `references/design_review.md` | Wie Bildschirme, Navigation und Namen beurteilt und typische KI-Vorlagen gezählt werden |
| `references/verification.md` | Wie die Prüfung selbst geprüft wird |
| `references/report.md` | Berichtsvorlage |
| `references/pitfalls.md` | Bekannte Fallen |
| `references/bibliography.md` | Literatur und Annahmen |
| `scripts/plan.py`, `data/concept.json`, `references/concept.md` | Prüfung einer Idee und ihre Fragen |
| `scripts/scan_repo.py` | Messen |
| `scripts/mutate_check.py` | Eine Kopie absichtlich beschädigen |
| `scripts/review.py` | Ordnen und berichten |
| `scripts/lang.py`, `data/lang/` | Berichte auf Englisch und Deutsch und ihre Übersetzungen |
| `scripts/gen_docs.py`, `scripts/check_docs.py` | Dokumente neu erzeugen, Abweichungen finden |
| `scripts/build_skill.py` | Erzeugt die `.skill`-Datei |
| `examples/solo_developers.personas.json` | Personas von Einzelentwicklern, die diesen Skill nutzen (Format von persona-builder, überwiegend Annahmen) |
| `examples/selftest.sh`, `examples/check_lang.py` | Selbsttest an erfundenen Apps, Prüfung auf fehlende Übersetzungen |

## Grenzen

- Personas ersetzen weder echte Nutzer noch Fachleute.
- Die Messung sucht feste Muster; ein fehlender Treffer beweist nicht, dass es das Problem nicht gibt. Endgültige Entscheidungen zu Sicherheit und Recht brauchen Fachwerkzeuge und Fachleute.
- Gezählt werden Merkmale typischer Vorlagen. Der Skill behauptet nie, wer oder welche KI eine Seite gemacht hat.
- Schweregrade, Gewichte und Schwellen sind Annahmen. Geheimnisse werden nur in den aktuellen Dateien gesucht, nicht im Verlauf.

MIT License
