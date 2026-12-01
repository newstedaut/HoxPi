# FUND: Warum hält die Hoval nach einem WW-Ladeabbruch das Soll auf dem Ist-Wert? (25.11.2026, Claude im Chat mit Betreiber)

Anlass: 24.11.2026 Abendladung 17:54–18:12 endete bei ~46 °C, danach 1499 (WW-Soll aktiv) = 46,3 °C bei 1497 = 52,0 °C (MD-365, Handprobe Claude: Volllogger 18:15:01–19:05:02, 11 Zeilen, 463 roh).

## Belegt
- **Mechanismus „Ladungsabbruch“ ist dokumentiert**, in der Anleitung des baugleich nummerierten OEM-Reglers Hautec SE 6024 WPC, S. 25, Abschnitt 3.3.15 (https://www.manualslib.de/manual/111332/Hautec-Se-6024-Wpc.html?page=25), zitiert in `C:\Users\user\Claude\Projects\Heizung\Hoval-Doku\Recherche_07-034_Energiezwangswahl_20260910.md`:
  - „Mit dem Einsteller 05-081 kann zusätzlich eine Zeitbegrenzung für die Warmwasserladung eingestellt werden. Dauert die Ladung länger als die eingestellte Zeit, wird ebenfalls der Istwert als temporärer Sollwert für die nächste Ladephase gespeichert.“
  - Abschnitt „Durch Wärmeerzeugerabschaltung“: „Mit der Einstellung Modus Ladepumpennachlauf (05-005) auf 2, wird diese Funktion aktiviert.“ Ist 05-011 auf 6 (Nachladung), lädt der Heizstab fertig (max. 05-082).
- **Bei dir:** 05-005 = 2 und 05-011 = 2 (Anlagendokumentation [Schema-Nr.], Blatt 7). Die Funktion „Ladungsabbruch“ ist also aktiv, eine Heizstab-Nachladung nicht.
- Hoval-Originaltemplate `C:\Users\user\Claude\Projects\Heizung\Loxone-Templates\Hoval Heating & Cooling\MB_Hoval Heating  Cooling.xml`: liest 1499 nur als Status („State Hot Water Storage Targettemperature“), schreibt 1497 und 1496. Eine Logik für den Abbruchfall enthält es nicht. 1504 kennt u. a. „5 = Interruption“ und „8 = Reduced charging mode“.
- Web-Recherche 25.11. (Agent): Öffentlich keine TopTronic-E-Anleitung mit Gruppe 05 erreichbar. Hoval Modbus-Seite: geschriebenes Soll bleibt aktiv bis zum nächsten Wert (https://www.hoval.com/en/modbus). Forum: 15 min Verdichter-Zwangspause bestätigt (https://www.energiesparhaus.at/forum-hoval-ultrasource-lwp-allgemeiner-austausch-und-anlage-optimieren/56645_3).

## Wahrscheinlich (Begründung des Herstellers)
- Zweck ist Schutz gegen eine **Endlosladung**: Schaltet der Wärmeerzeuger während der Ladung ab (Vorlaufgrenze 62 °C, Abtauung, Störung) oder dauert sie zu lange, gilt das Soll als „derzeit nicht erreichbar“. Der Regler merkt sich den erreichten Ist-Wert als Soll, damit er nicht sofort wieder anfordert und die WP takten lässt. Erst wenn das WW um die Einschaltdifferenz (05-000, 5 K) unter diesen temporären Wert fällt, startet die nächste Ladung.
- Für eine überdimensionierte WP mit 15 min Stehzeit ist das ungünstig: Am 24.11. lief der Verdichter nur ~3 min der Ladung, dann griff der Abbruch.

## Vermutung / offen
- Welcher Auslöser am 24.11. 18:12 griff (Wärmeerzeugerabschaltung nach 05-005 oder Zeitgrenze 05-081)? 05-081 hat ein 0,5-h-Raster, 20 min passt dazu nicht. Klärt MD-367 aus den Daten.
- Ob eine Loxone-Flanke auf 1497 den temporären Sollwert löscht: MD-365 sagt „normale Flanken beenden es nicht“, nur das Absinken des Ist um die Hysterese. Dann hilft Neuschreiben von 1497 **nicht**.

## Was bringt uns das
- Das Verhalten ist kein Fehler, sondern eine Hoval-Schutzfunktion, und sie ist bei dir eingeschaltet.
- Hebel, falls MD-367 echte Komfortlücken zeigt: (a) 05-005 am Bedienteil von 2 auf einen Wert ohne Ladungsabbruch stellen (Fachmann-Ebene, nur mit Betreiber, Rückweg 2), (b) Loxone startet die Abendladung früher, damit die Stehzeit nicht ins Ladefenster fällt, (c) nur wenn MD-367 zeigt, dass eine 1497-Änderung den Wert löst: Loxone ändert 1497 nach Abbruch kurz.