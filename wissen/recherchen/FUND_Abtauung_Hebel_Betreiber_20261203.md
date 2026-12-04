# FUND: Abtauung – Stellhebel für den Betreiber (03.12.2026)

Karte Zeile Nr. 7 „Abtauung“. Entscheidungsfrage: Lohnt ein Versuch, die Abtauungen zu verringern, und mit welchem Hebel?
Messlage (eigene Daten, 19.11.–03.12.2026): 4,6 Abtauungen pro Tag bei −5…+2 °C. Je Abtauung ~0,66 kWh el inkl. nachgeliefertem Wärmeentzug. Das sind 13,4 % des Heizstroms. Abtaustart im Mittel nach ~240 min kumulierter Laufzeit oder früher.

**Abgrenzung zu früheren Funden (nicht wiederholt):** Häufigkeits-Referenztabelle, BFE-Merkblatt, Vocale/ORNL/NREL → `FUND_Abtauung_Referenzwerte_Haeufigkeit_Dauer_20261023.md`. Startlogik Bedarfsabtauung, CAREL, DIE KÄLTE 2000 → `FUND_Abtau_Startbedingungen_20261029.md`. Parameter 33-281/282/[Nummer], 34-054 → `FUND_Abtauung_20261015.md`. Neu ist hier nur Folgendes.

## 1. Belegt (Quelle gelesen, Aussage sinngemäß oder wörtlich)

1. **Lüfter-Luftmenge beeinflusst Reifbildung stark, und zwar nichtlinear.** Laborversuch bei Normbedingung 2 °C trocken / 1 °C feucht: Bei Absenken der Luftmenge von 100 % auf 36 % steigen die Frost-/Abtauverluste. Bei 36 % sinkt die Heizleistung um 51,5 % und der COP um 38,8 %. Die Bereifungsrate hat ein Maximum bei 74 % Luftmenge (0,92 g/m²·min). Die Autoren leiten eine „minimum frosting suppression airflow rate“ ab.
   Quelle: Energy and Built Environment, Okt. 2024 – https://doaj.org/article/bf2c4670be5e4a90a2e386c7d7bebd1e
2. **Doppelte Luftmenge plus doppelte Verdampferfläche senkt die Bereifungsrate um 37–40 %.** Feldvergleich zweier gleich großer, leistungsvariabler L/W-WP. Die Frost-/Abtau-Verlusteffizienz sinkt um 31–34 %, die Betriebsleistung steigt um 5–22 %.
   Quelle: Liang et al. 2020, Energy and Buildings 224, 110266 – https://research.polyu.edu.hk/en/publications/field-investigations-on-frosting-suppression-for-variable-capacit/
3. **Die Betriebsstrategie in Teillast (wie die Leistung auf Verdichter/Kreise verteilt wird) ändert die Bereifung um ~38 %.** Feldtest in Guiyang (Winter-rF > 80 %). Die Bereifungsrate sinkt um 38–39 %, der COP steigt um 5–14 %.
   Quelle: Liang et al. 2019, IIR-Kongress Montréal, Paper 1158 – https://iifiir.org/en/fridoc/a-field-study-on-frosting-suppression-for-air-source-heat-pumps-by-35107
4. **Längere Mindestlaufzeit zwischen Abtauungen (4 h) senkt den Abtauanteil deutlich.** Kältefeldtest (Alaska), Split-WP. Die „defrost-aggressive“ Werkslogik taute teils alle ~45 min ab, auch ohne Bedarf (visuell geprüft). Die „efficiency-focused“ Logik verlangt mindestens 4 h Heizlaufzeit zwischen zwei Abtauungen. Damit sinkt die Abtauzeit als Anteil der Heizlaufzeit unter −15 °C um 72–86 %, und der integrierte COP steigt „signifikant“. Wannenheizung: 5–13 % der Leistung → unter 2 %. Bei sehr hoher Last ist kaum Unterschied.
   Quelle: Munk et al. 2026, Energies 19(3), 733 – https://www.mdpi.com/1996-1073/19/3/733
5. **Schweizer Feldmessung FAWA (Modellannahme aus Felddaten):** Abtauung zwischen −10 und +10 °C, Maximum bei −1 °C. Dort liegt der Anteil der Abtauenergie (Prozessumkehr) am Energieumsatz der WP bei **7 %** und fällt linear zu den Endpunkten ab (S. 19–20). Außerdem: „tauen Anlagen im Feldbetrieb durchschnittlich weniger ab, als während einer Prüfstandsmessung nach EN 255“, wegen „natürliche[r] Abtauung während Stillstandszeiten, die Regelung und real tiefere[r] Luftfeuchten“ (S. 30).
   Quelle: FAWA-Schlussbericht – https://www.fws.ch/wp-content/uploads/2018/06/FAWA_Schlussbericht.pdf
6. **US-Feldmonitoring 21 Häuser (BNL/DOE 2023):** Die Abtau-Laufzeit lag bei Luft/Wasser- und Split-Geräten unter 4 % der Betriebszeit, bei Kanalgeräten unter 10 %. Die Dauer reicht von ~30 s bis 15 min. Der Abtauanteil steigt zu tiefen Außentemperaturen hin. Die meisten WP liefen nahe ihrer Minimalleistung (überdimensioniert).
   Quelle: BNL Report 224785 – https://www.osti.gov/servlets/purl/2000471
7. **Aufstellung:** „Vermeiden Sie starken Wind am Lufteintritt, indem Sie das Gerät quer zur Hauptwindrichtung positionieren.“ Dazu: ein „erhöhte[r] Standort, der im Winter nicht erheblichen Schneemengen ausgesetzt ist“, sowie ein „Kies- und Schotterbett für den Kondensatablauf“. Abtauung selbst wird dort nicht behandelt.
   Quelle: Energie- und Umweltagentur NÖ – https://www.energie-noe.at/download/Infoblatt_Aufstellort_Luft_Wasser_WP_barrierefrei_Web.pdf
8. **iDM öffentlich (EN-Seite „Defrost Impact“):** Keine Abtau-Parameter und keine Prozentwerte. Abtauung „is automatically managed by the system“. Als Einflussgrößen nennt die Seite Feuchte, Aufstellung der Außeneinheit, Regelungsoptimierung, Inverter-Verdichter und „intelligent airflow management“ (nur als Herstellerdesign).
   Quelle: https://www.idm-energie.at/en/heat-pump-efficiency/defrost-impact/

## 2. Wahrscheinlich (Physik oder Übertragung, nicht für C17 gemessen)

- **Niedrigere Verdichterleistung → höhere Verdampfungstemperatur → weniger Reif pro Betriebsstunde.** Das folgt aus Fund 3 und den Grundlagen in den früheren FUND-Dateien. Für die C17 ist das ein **schwacher Hebel**, weil sie im Heizbetrieb ohnehin meist an der Minimalmodulation (~35 %) läuft (Überdimensionierung, vgl. BNL Fund 6).
- **WW-Ladung ist sehr wahrscheinlich der Hauptbereifer.** Das WW braucht ~70 % des WP-Stroms. Dabei laufen Verdichterleistung und Kondensationstemperatur höher, dadurch liegt T_verd tiefer und die Reifrate steigt. Daraus folgt der Hebel, die WW-Ladung in die warme, trockenere Tageszeit zu legen (Mittag/Nachmittag, oft > 0 °C und geringere rF, dazu PV). In den Taktpausen kann der Reif bei > 0 °C dann passiv abschmelzen (FAWA Fund 5: „natürliche Abtauung während Stillstandszeiten“).
- **Der Gradminuten-Start (33-320 = 45 kmin) ist schon eine Bedarfslogik.** Unser Intervall von ~240 min Laufzeit entspricht etwa der „efficiency-focused“ 4-h-Regel aus Fund 4. Der Spielraum über einen längeren Abstand ist daher klein. Mehr Abstand bedeutet mehr Eis, längere Abtauung und das Risiko einer Unvollständig-Abtauung bei Nebel und Schnee.
- **Unser Anteil von 13,4 % ist vermutlich nicht direkt mit FAWA (max. 7 %) vergleichbar.** Wir rechnen den nachgelieferten Wärmeentzug elektrisch ein und beziehen auf den Heizstrom, nicht auf den gesamten Energieumsatz. Mit gleicher Bezugsbasis gerechnet liegt er wahrscheinlich bei ~6–9 %. Das muss nachgerechnet werden.
- **Lüfterdrehzahl:** Nach Fund 1 ist eine niedrige Drehzahl (Schall/Nacht) bei Frostbedingungen kontraproduktiv. Wir können sie aber nur lesen (X4/Slave 6, nie beschreiben).

## 3. Nicht gefunden

- Öffentliche iDM- oder Hoval-Angaben zu **betreiberseitig** verstellbaren Abtauparametern für die AERO SLM / UltraSource B. Die Fachmann-Parameter 33-xxx und 34-xxx stammen nur aus Foren (siehe ältere FUND-Dateien).
- Ein Prozentwert der Abtauenergie aus dem Fraunhofer-ISE-Feldtest (WP-Effizienz, WP im Bestand). Die Pressetexte nennen keinen. Die Langfassung https://wp-monitoring.ise.fraunhofer.de/wp-effizienz/download/wp_effizienz_endbericht_langfassung.pdf habe ich nicht vollständig durchsucht.
- Ein IEA-HPT-Annex mit Abtau-Anteil: Das SP-Dokument war nicht lesbar (Binärdaten). WPZ Buchs: Kein öffentlicher Bericht mit Abtau-Prozentwerten gefunden.
- Keine Studie, die gezielt die Abtauhäufigkeit bei rund 1000 m / Alpennebel misst.
- Keine Quelle für den Effekt der Vorlauftemperatur auf die Abtauhäufigkeit bei gleicher Verdichterdrehzahl.

## 4. Was bringt uns das (messbar an unserer Anlage)

| Hebel | Machbar? | Erwartung | Messbar über |
|---|---|---|---|
| **A. WW-Ladung zeitlich verschieben** (Hauptladung Mittag/Nachmittag statt Nacht/Morgen; Nachtabsenkung 45 °C beibehalten) | ja, Loxone/TopTronic-Zeitprogramm, ohne Kältekreis-Eingriff | wahrscheinlich der größte Hebel, weil WW ~70 % des Stroms braucht | Abtauungen je WW-Ladung vs. je Heiz-Laufstunde aus dem Volllogger trennen. 7 Tage A/B bei ähnlichem Wetter |
| B. Abtauungen nach Betriebsart zuordnen (WW vs. Heizen) | reine Auswertung | Voraussetzung für A | Volllogger: Betriebsart vor dem Abtaustart, T_verd/Saugdruck, Verdichterleistung |
| C. Längere Mindestlaufzeit / Gradminuten 33-320 erhöhen | nur mit Freigabe und Rückweg; Fachmann-Parameter | klein (wir sind schon bei ~4 h) | Abtaudauer und ΔT_Puffer je Abtauung. Bei langen oder abgebrochenen Abtauungen (> 15 min) sofort zurück |
| D. Lüfterdrehzahl während Bereifung | nur lesen (X4, Slave 6) | prüfen, ob der Lüfter nachts gedrosselt läuft (Fund 1) | Sniffer X4: Drehzahl vs. Abtauintervall |
| E. Aufstellung (Wind quer, Schnee, Kondensatablauf frei) | Sichtprüfung vor Ort / Foto | nur relevant bei Auffälligkeit | Foto der Außeneinheit bei Ostwind/Schnee, Eisreste nach Abtauende |
| F. Bezugsbasis 13,4 % neu rechnen (thermisch/Gesamtumsatz wie FAWA) | Auswertung | Einordnung: liegt vermutlich im normalen Bereich | Logger |

**Einschätzung (wahrscheinlich):** 4,6 Abtauungen pro Tag bei −5…+2 °C sind im Literaturvergleich niedrig (BFE/Forum: 0,7–1,5 pro Laufstunde). Die Regelung ist schon sparsam. Ein Versuch lohnt nur als **Hebel A (WW-Zeitfenster)**, weil er ohne Kältekreis-Eingriff auskommt und sauber zu messen ist. Erwartung: höchstens 1–2 Abtauungen pro Tag weniger, also ~0,7–1,3 kWh/Tag. An den Abtauparametern zu drehen (C) lohnt das Risiko nicht.