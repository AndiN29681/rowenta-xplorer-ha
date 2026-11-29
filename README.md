# Rowenta X-plorer für Home Assistant

Lokale Steuerung der Rowenta X-plorer Serie 75/95 (App „Rowenta X-plorer Series 75&95“)
über das Tuya-Protokoll 3.3. Die Cloud wird nur einmal bei der Einrichtung benutzt, um den
Local Key zu holen.

Getestet mit Produkt `i7su4oixgmuxz2cc` (X-plorer Serie 95, Firmware 2550).

## Installation

**Manuell:** Den Ordner `custom_components/rowenta_xplorer` nach
`<HA-config>/custom_components/` kopieren und Home Assistant neu starten.

**HACS:** *HACS → ⋮ → Benutzerdefinierte Repositories* →
`https://github.com/AndiN29681/rowenta-xplorer-ha`, Typ *Integration*. Danach „Rowenta X-plorer“
herunterladen und Home Assistant neu starten.

Danach: *Einstellungen → Geräte & Dienste → Integration hinzufügen → Rowenta X-plorer*.

- **App-Konto (empfohlen):** E-Mail und Passwort der App eingeben. Danach die IP des Roboters angeben.
  Das Passwort wird nicht gespeichert.
- **Manuell:** IP, Device ID und Local Key direkt eintragen.

Wichtig: Der Roboter braucht eine feste IP-Adresse (im Router einstellen). Wird der Roboter neu
mit der App gekoppelt, ändert sich der Local Key. Dann die Integration löschen und neu einrichten.

## Entities

| Entity | DP |
|---|---|
| Staubsauger: Start / Pause / Stopp / zur Station / Saugstärke / Suchen | 101, 102, 103, 109, 13 |
| Sensoren: Akku, Status, aktuelle und gesamte Dauer/Fläche, Anzahl Reinigungen | 106, 105, 107/108, 116–118 |
| Sensoren: Restlebensdauer Seitenbürste / Hauptbürste / Filter | 119 / 120 / 121 |
| Sensor: Fehler (Bitmap → `E1,E3…`) | 122 |
| Auswahl: Wassermenge, Reinigungsmodus | 110, 104 |
| Schalter: Nicht stören, Auto-Boost, Y-Wischmuster | 113, 137, 139 |
| Zahl: Lautstärke 0–10 | 114 |
| Buttons: Zähler Bürsten/Filter zurücksetzen | 115 |
| Binärsensor: Mopp eingesetzt | 138 |

## Karte (optional)

Die Karte liegt nur in der Tuya-Cloud. Unter *Geräte & Dienste → Rowenta X-plorer → Konfigurieren*
das App-Konto eintragen. Dann erscheint die Bild-Entity **Karte** mit Räumen, Wänden,
Sperrzonen (rot umrandet), Station (rot), letztem Fahrweg (weiß) und Roboterposition (blau).
Raumnummern werden eingezeichnet. Aktualisierung: alle 30 s während der Reinigung, sonst alle 15 min.

Achtung: Dafür werden E-Mail und Passwort in Home Assistant gespeichert (`.storage`).
Feld *E-Mail* leer lassen schaltet die Karte wieder ab.

Kartenformat (vom Gerät ermittelt): `<prefix>/layout/lay.bin` ist JSON mit einem
LZ4-komprimierten, base64-kodierten Pixelraster (127 = unbekannt, 0 = Wand, 1…n = Raum,
255 = Hindernis; 0,05 m/px; Koordinaten in mm). `route/rou.bin` ist JSON mit `posArray` in mm.

## Raumreinigung

Die Raumnummern stehen auf der Karte (und im Attribut `rooms` des Staubsaugers).

```yaml
action: rowenta_xplorer.clean_rooms
target:
  entity_id: vacuum.rowenta_x_plorer
data:
  rooms: [3, 9]
```

Der Befehl wird lokal über DP 124 gesendet (am X-plorer 95 getestet). Er braucht die
Karten-ID: Die kommt aus der Karte, wenn sie aktiviert ist, oder wird gelernt, sobald einmal
in der App eine Raumreinigung gestartet wurde. Alternativ `map_id` mitgeben.

## Ausprobieren weiterer DPs

```yaml
action: vacuum.send_command
target:
  entity_id: vacuum.rowenta_x_plorer
data:
  command: set_dp
  params: {dp: 104, value: smart}
```

## Offene Punkte / Annahmen

- Start (101), Pause (102) und Station (103) sind am X-plorer 95 getestet.
- Verschleißteile: Die DPs 119–121 werden als *verbrauchte* Sekunden bis zum Höchstwert gedeutet.
  Mit der Anzeige in der App abgleichen.
- Gesamtdauer (116) wird in Sekunden angenommen.
- Raumreinigung: Bedeutung von `cleanId: [-3]` unbekannt, wird wie in der App gesendet.

## Danke

Login, Signatur und OEM-Konstanten stammen aus
[robottino-rs](https://github.com/bennesp/robottino-rs) (MIT). Inoffiziell, keine Verbindung zu
Groupe SEB/Rowenta oder Tuya.
