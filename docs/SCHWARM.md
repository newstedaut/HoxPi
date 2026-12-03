# Schwarmwissen / Swarm knowledge

**English summary below.**

HoxPi-Installationen können anonym Strukturwissen austauschen. So sieht jede Anlage, was bei
baugleichen Anlagen anders ist, und das Projekt lernt, welche Datenpunkte es wirklich gibt.

**Aus, bis du zustimmst.** Der Installer fragt „Schwarmwissen einschalten? [j/n]“ ohne Vorgabe.
Später: Dashboard → *Sicherheit → Funktionen → Schwarmwissen*.

## Was gesendet wird

Ansehen, bevor oder nachdem du zustimmst: `python3 /home/admin/hoxpi_schwarm.py --show`

```json
{"v": 1, "hoxpi": "1.2.0",
 "units": {"1": {"ok": ["2-0-4", "10-1-29050"], "never": ["10-1-2053"]}},
 "faults": [121]}
```

- `units`: je Gerät am Bus (Unit-Nummer) die Datenpunkte (`fg-fn-dp`), die antworten (`ok`) und
  die seit dem Start nie geantwortet haben (`never`)
- `faults`: Nummern der Störungen des Wärmeerzeugers aus den letzten 90 Tagen (ohne Zeitpunkte)
- `hoxpi`: Versionsnummer

**Nicht** gesendet werden: Messwerte, Sollwerte, Zeitreihen, Zeitpunkte von Störungen, Namen,
Seriennummern, Adressen, Standort, Netzwerkdaten.

## Wie es übertragen wird

- Dezentral über öffentliche [Nostr](https://github.com/nostr-protocol/nips)-Relays. Es gibt
  keinen HoxPi-Server. Fällt ein Relay aus, nehmen alle gemeinsam das nächste.
- Der Pi baut **nur ausgehende** verschlüsselte Verbindungen auf (`wss://`). Kein offener Port,
  keine Portfreigabe.
- Jedes Paket ist mit einem zufälligen Schlüssel unterschrieben, der auf dem Pi erzeugt wird
  (`/home/admin/hoxpi-schwarm.key`) und nichts über dich aussagt.
- Einmal am Tag wird gelesen. Gesendet wird nur, wenn sich das Paket ändert, sonst einmal pro Woche.
- Die Relay-Betreiber sehen die IP-Adresse der Verbindung, wie jeder Webserver. Im Paket steht sie nicht.
  Was auf den Relays liegt, ist öffentlich lesbar.

## Was zurückkommt

Der Pi liest die Pakete der anderen, prüft jede Unterschrift und zählt selbst aus:

| Hinweis | Bedeutung |
|---|---|
| Nur bei dir ohne Antwort | Datenpunkt antwortet bei mindestens 3 baugleichen Anlagen, bei dir nicht: Fühler nicht verbaut oder nicht angeschlossen? |
| Überall ohne Antwort | Datenpunkt antwortet bei keiner Anlage: kein Fehler bei dir |
| Häufige Störungen | Störungsnummern, die mindestens 3 Anlagen in 90 Tagen hatten: „ist das normal?“ |

„Baugleich“ heißt: dieselbe Unit und mindestens 80 % dieselben antwortenden Datenpunkte. Eine
Belaria wird also nicht mit einer UltraSource verglichen. Solange weniger als 3 baugleiche
Anlagen mitmachen, gibt es keine Hinweise.

## Sicherheit

- **Der Schwarm ändert nur Anzeige und Hinweise.** Kein Paket kann etwas an einer Anlage
  schreiben oder eine Einstellung ändern. Das Skript liest nur zwei Dateien der Bridge und
  spricht nie mit der Anlage.
- Fremde Pakete werden streng geprüft (Unterschrift, Aufbau, Größe) und im Dashboard nur als
  Text angezeigt.
- Die Schwelle von 3 Anlagen schützt vor Zufall, nicht vor jemandem, der absichtlich viele
  falsche Pakete erzeugt. Deshalb bleibt es bei Hinweisen.
- Relay-Adressen kommen nur aus dem Programm, aus einer vom Projektschlüssel unterschriebenen
  Liste oder aus deiner eigenen Einstellung (`"schwarm": {"relays": ["wss://…"]}`), nie von
  anderen Teilnehmern.
- Harte Grenzen gegen böswillige Relays: Zertifikatsprüfung, Größen- und Zeitlimits je Relay,
  höchstens 15 Minuten je Lauf, nie zwei Läufe gleichzeitig.
- Nur Python-Standardbibliothek, keine zusätzlichen Pakete.

## Abschalten

Im Dashboard ausschalten oder `"schwarm": {"enabled": false}` in `/home/admin/hoxpi-features.json`.
Beim nächsten Lauf bittet der Pi die Relays, sein Paket zu löschen, und entfernt Schlüssel und
Ergebnisdatei. Pakete laufen außerdem nach 90 Tagen ab. Ob ein Relay die Löschbitte befolgt,
entscheidet sein Betreiber.

---

## English summary

HoxPi installations can anonymously exchange structural knowledge. **Off until you agree**: the
installer asks without a default; later use the dashboard (*Security → Functions → Swarm knowledge*).

- **Sent:** per bus unit the datapoints (`fg-fn-dp`) that answer and those that never answered, the
  numbers of the heat generator's faults of the last 90 days, the HoxPi version. Check it with
  `python3 /home/admin/hoxpi_schwarm.py --show`.
- **Never sent:** measured values, setpoints, time series, fault timestamps, names, serial numbers,
  addresses, location.
- **Transport:** public Nostr relays, outbound `wss://` only, no HoxPi server, no open port. Packets
  are signed with a random key generated on the Pi. Relay operators see the connection's IP address
  like any web server; stored packets are publicly readable.
- **Returned:** hints computed on your Pi from at least 3 systems of the same build (same unit and
  at least 80 % identical answering datapoints): silent only on yours, silent everywhere, common faults.
- **Safety:** the swarm only changes what is displayed. It can never write to a heating system.
- **Turning off** withdraws your packet (deletion request to the relays) and removes key and result
  file; packets also expire after 90 days.
