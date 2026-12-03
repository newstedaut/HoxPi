# ANALYSE Karte Nr 20 – Herstellerreferenz: Haken-Prüfung nach Abnahme MD-387/396/398/414

Erstellt 03.12.2026 ~21:00, Claude (Subagent Orchestrator), nur lesend. Keine Änderung an der Anlage.

## Ergebnis
**Haken unverändert: V ◐ · H ◐ · E ○** (Zeile 20 in `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\KARTE_100_Prozent.md` nicht geändert, daher kein `--anhaengen`).
Punktestand (lesend gerechnet, `cc_karte_punkte.py` ohne `--anhaengen`, 03.12.2026 20:57): 24 Zeilen, 4 fertig, 41,5 von 72 = 58 %, nach Gewicht 53 %. Zeile 20 Lücke 4,0 (Gewicht 2 × 2 fehlende Punkte).

## Maßstab (Kopf der Karte)
- V: vorher aufgeschriebene Regel hält an ≥ 5 echten Ereignissen, Trefferquote ≥ 90 %.
- H: Wert der Zeile in kWh/€ pro Jahr oder als Komfortwirkung beziffert.
- E: in Loxone/Hoval umgesetzt und abgenommen oder bewusst verworfen (mit Datum).

## Belege
| Paket | Ergebnisdatei / Prüfvermerk | Kernaussage | Sicherheit |
|---|---|---|---|
| MD-398 Datenblatt | `C:\Users\user\Claude\Projects\Heizung\HoxPi-Doku\ARGON_K20_Datenblatt_COP_20261128.md`, `...\ARGON_PRUEF_MD-398_20261203.md` | Nennwerte EN 14511 C (17): A2/W35 11,3 kW COP 4,5; Kennfeld A2/W35 Min 7,4 kW / 1,8 kW / COP 4,4. Unsere Heiz-AZ 08.–27.11. 3,97–4,04 (n = 20), ca. 10–12 % unter Nenn | Zahlen sicher, Vergleich wahrscheinlich |
| MD-414 Einsatzgrenzen | `...\ARGON_K20_Einsatzgrenzen_20261202.md`, `...\ARGON_PRUEF_MD-414_20261203.md` | Grenze −20/48, −5/62, +42/62 °C (Katalog S. 18). Kennfeld belegt 62 °C erst ab +2 °C. Unsere WW-Ladungen brechen bei −5…+0,7 °C bei 55,0–56,9 °C ein | Grenze sicher, Ursache Abregeln wahrscheinlich |
| MD-396 Werkseinst. TTE | `...\ARGON_K14_Werkseinstellungen_20261128.md`, `...\ARGON_PRUEF_MD-396_20261203.md` | 65 Parameter abgeglichen, 5 Versuchskandidaten (07-001, 05-005, 05-001, 05-002, 05-003). Quelle ist TTE-FW-Anleitung, nicht WEZ | Istwerte sicher, Werkswerte WEZ wahrscheinlich |
| MD-387 Werkseinst. K5 | `...\ARGON_K5_Werkseinstellungen_20261126.md`, `...\ARGON_PRUEF_MD-387_20261203.md` | Abweichungsliste mit Grund je Parameter; Werkswert-Spalte widerspricht MD-396 (05-000/05-001) | sicher (Widerspruch belegt) |

Selbst nachgeprüft: `C:\Users\user\Claude\Projects\Heizung\Hoval-Doku\_web_20260910\hoval_US-B-cf-cp_Katalog.pdf`, Seite 24 (Textauszug pypdf): Zeile tVL 35 / tQ 2 = `17.4 5.2 3.4 7.4 1.8 4.4`; Zeilen tVL 62 bei −7…−18 °C nur Striche. [sicher]

## Begründung je Haken
- **V bleibt ◐.** Es gibt keine vorher aufgeschriebene Regel, die an ≥ 5 Ereignissen geprüft wurde. Die Herstellergrenze als Regel („62 °C ab −5 °C erreichbar“) wird von unseren Frost-Ladungen gerade *nicht* gehalten (55–57 °C). Die Gegenregel „unter +1 °C außen Abbruch bei ~56 °C“ ist nachträglich aus MD-411/413 abgeleitet, nicht vorab notiert und an neuen Ladungen geprüft. [sicher]
- **H bleibt ◐.** Komfortwirkung WW (52 °C bei Frost ohne Heizstab erreichbar, 55/57 °C erst über +1 °C) ist benannt, aber [wahrscheinlich]. Die Werkswert-Kandidaten sind in kWh/Tag geschätzt (07-001 → 1 K: 0,25–0,35 kWh el./Tag; 05-005: 1,5–2,5; 05-001: ~0,15), alle als [Vermutung] gekennzeichnet; 05-002 und 05-003 ohne Zahl. Die 10–12 % AZ-Abstand zum Nenn-COP sind nicht in kWh/Jahr umgerechnet. Kein belastbarer Jahreswert. [sicher]
- **E bleibt ○.** Keiner der Kandidaten ist umgesetzt oder bewusst verworfen; MD-387 nennt die Liste „entscheidungsreif für Betreiber“, eine Entscheidung mit Datum liegt nicht vor. [sicher]

## Auffälligkeiten (vor Entscheidung klären)
- **Widerspruch 05-002:** K14 (Kandidat 4) führt unseren Istwert als 0,1 h und schlägt 0,0 h vor; K5/MD-387 und K5 Z. 160 belegen, dass 05-002 seit 11.09.2026 bereits 0,0 h ist. Kandidat 4 ist damit vermutlich gegenstandslos. [wahrscheinlich]
- **Werkswert-Quelle:** 05-000/05-001/07-001 haben je nach Quelle (TTE-FW, OEM Walter Meier, UltraSource-Auslieferung) verschiedene Werkswerte; MD-387 verlangt Vereinheitlichung. [sicher]
- 07-008 = 37 °C deckelt das Loxone-Soll (max. 40 °C) bei starkem Frost. [wahrscheinlich]

## Was bringt uns das
- Herstellermaßstab je Betriebspunkt ist am Original belegt → `cc_kpi_wirkungsgrad.py` kann „besser/schlechter als Hersteller“ ausweisen (Vorschlag Zielwert Nenn-COP × 0,9).
- Der WW-Einbruch bei ~56 °C unter +1 °C ist kein normales Datenblattverhalten → Ursachensuche (Kältekreisdaten beim Einbruch, nur lesend) ist gerechtfertigt.
- Die Werkswertliste schließt versteckte Fehlparameter weitgehend aus; übrig bleiben wenige, gezielte Versuchskandidaten.

## Offen – Weg zu V/H/E ●
1. **V:** Regel vorab notieren („Außen ≤ +1 °C → WP-VL-Max WW 55–57 °C; > +1 °C → ≥ 61 °C“ und „Heiz-AZ je Band ≥ 0,9 × Nenn-COP“) und an ≥ 5 neuen Ladungen/Tagen prüfen.
2. **H:** AZ-Abstand zum Nenn-COP und Kandidaten 07-001/05-005 in kWh/Jahr umrechnen, mit Messung statt Vermutung (Versuch nach Ende Ruhephase E55, 04.12.2026).
3. **E:** Betreiber entscheidet je Kandidat ja/nein mit Datum (vorher Widerspruch 05-002 und Werkswert-Spalte MD-387/396 bereinigen).