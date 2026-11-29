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

Zum Ausprobieren weiterer DPs:

```yaml
action: vacuum.send_command
target:
  entity_id: vacuum.rowenta_x_plorer
data:
  command: set_dp
  params: {dp: 104, value: smart}
```

## Offene Punkte / Annahmen

- Start (101), Pause (102) und Station (103) folgen dem Tuya-Standardschema, sind aber noch nicht am Gerät getestet.
- Verschleißteile: Die DPs 119–121 werden als *verbrauchte* Sekunden bis zum Höchstwert gedeutet.
  Mit der Anzeige in der App abgleichen.
- Gesamtdauer (116) wird in Sekunden angenommen.
- Raumreinigung und Karte (DPs 123–127, base64-JSON) sind noch nicht umgesetzt.

## Danke

Login, Signatur und OEM-Konstanten stammen aus
[robottino-rs](https://github.com/bennesp/robottino-rs) (MIT). Inoffiziell, keine Verbindung zu
Groupe SEB/Rowenta oder Tuya.
