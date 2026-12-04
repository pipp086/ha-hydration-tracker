# Hydration Tracker (Trinkerinnerung) für Home Assistant

Trinkerinnerungen per Push aufs Handy, Trinkprotokoll pro Person und eine fertige Dashboard-Karte. Alles läuft in einer Integration, ohne Helfer, Skripte oder Automationen.

![Screenshot](docs/screenshot.png)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=pipp086&repository=ha-hydration-tracker&category=integration)
[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=hydration_tracker)

*English below.*

## Funktionen

- **Pro Person ein Eintrag.** Jede Person hat ein eigenes Ziel, ein eigenes Protokoll, eigene Erinnerungen und ein eigenes Handy.
- **Push-Erinnerung** über die Companion App (iOS und Android):
  - Schnelltasten wie „250 ml Wasser“ und „500 ml Wasser“.
  - Freitext-Antwort, z. B. `Kaffee 200` oder `0,5 l Sprudel`.
  - Danach eine stille Bestätigung.
- **Erinnerungen nur, wenn nötig:**
  - nur innerhalb des Zeitfensters,
  - nur wenn seit dem Intervall nichts getrunken wurde,
  - optional keine mehr, sobald das Ziel erreicht ist.
- **Soll-Kurve:** Wie viel sollte man bis jetzt getrunken haben? Die Karte zeigt, ob man im Plan liegt.
- **Serie:** Tage in Folge mit erreichtem Ziel.
- **Tagesdetails:** Ein Tipp auf einen Tag in der 14-Tage-Übersicht zeigt, wann welche Getränke getrunken wurden. Mit den Pfeilen blätterst du bis zu 60 Tage zurück.
- **Verlauf** der letzten 60 Tage. Die Tagesmenge ist ein `total`-Sensor und erscheint daher auch in den Langzeitstatistiken.
- **Dashboard-Karte** `custom:hydration-tracker-card`:
  - wird automatisch mitgeladen, keine Ressource nötig,
  - hat einen visuellen Editor,
  - ist responsiv (Desktop drei Spalten, Handy eine Spalte),
  - ist auf Deutsch und Englisch.

## Installation

### HACS (benutzerdefiniertes Repository)
1. HACS → ⋮ → *Benutzerdefinierte Repositories* → URL dieses Repos, Typ **Integration**.
2. *Hydration Tracker* installieren und Home Assistant neu starten.

### Manuell
Den Ordner `custom_components/hydration_tracker` nach `/config/custom_components/` kopieren und Home Assistant neu starten.

## Einrichtung

*Einstellungen → Geräte & Dienste → Integration hinzufügen → Hydration Tracker.* Einmal pro Person einrichten.

| Feld | Bedeutung |
|---|---|
| Name | z. B. `Anna`. Daraus werden die Entitäts-IDs. |
| Tagesziel / Intervall | z. B. 2000 ml und 90 min. Beides ist später im Dashboard änderbar. |
| Erinnern von / bis | Zeitfenster für Erinnerungen |
| Benachrichtigungsdienst | z. B. `notify.mobile_app_mein_handy`. Leer lassen bedeutet keine Push-Nachrichten. |
| Nach Zielerreichung nicht mehr erinnern | selbsterklärend |
| Schnelltasten | `Wasser 250, Wasser 500, Kaffee 200`. Die ersten beiden erscheinen in der Push-Nachricht. |
| Glasgröße | für die Glas-Anzeige und als Standardmenge |

Benachrichtigungsdienst, Schnelltasten und Glasgröße lassen sich später unter *Konfigurieren* ändern.

## Entitäten (pro Person)

Die Entitäts-IDs richten sich nach der Systemsprache. Bei Deutsch zum Beispiel:

| Entität | Beschreibung |
|---|---|
| `sensor.<name>_heute_getrunken` | Menge heute in ml. Die Attribute enthalten Protokoll, Aufteilung, Verlauf usw. |
| `sensor.<name>_ziel_erreicht_in_folge` | Serie in Tagen |
| `sensor.<name>_letztes_getrank` | Zeitstempel |
| `sensor.<name>_nachste_erinnerung` | Zeitstempel |
| `number.<name>_tagesziel`, `number.<name>_erinnerungsintervall` | einstellbar |
| `time.<name>_erinnern_ab`, `time.<name>_erinnern_bis` | Zeitfenster |
| `switch.<name>_erinnerungen` | Erinnerungen an/aus |
| `button.<name>_letztes_getrank_ruckgangig`, `button.<name>_test_erinnerung_senden` | |

## Dashboard-Karte

Die Karte ist für die volle Breite gebaut. Am besten legst du eine eigene Ansicht vom Typ **Abschnitte** an. Darin kommt ein Abschnitt, der über alle Spalten geht:

```yaml
title: Trinken
path: trinken
type: sections
max_columns: 3
sections:
  - type: grid
    column_span: 3
    cards:
      - type: custom:hydration-tracker-card
        entity: sensor.anna_heute_getrunken
        person: person.anna   # optional: Profilbild
        accent: "#f48fb1"     # optional: Akzentfarbe
        grid_options:
          columns: full
```

Den Code fügst du so ein: Ansicht anlegen, dann ✏️ → Ansicht bearbeiten → ⋮ → *Im YAML-Editor bearbeiten*. `max_columns` und `column_span` müssen gleich sein. Mit 4 wird die Karte breiter.

Für mehrere Personen legst du einfach eine Ansicht pro Person an.

## Aktionen

```yaml
action: hydration_tracker.add_drink
data:
  config_entry_id: <ID>        # im Aktions-Editor per Auswahlliste
  drink: Tee                   # optional, Standard: Wasser
  amount: 300
  notify: false                # optional: Bestätigung aufs Handy
```

Weitere Aktionen: `hydration_tracker.undo_last`, `hydration_tracker.reset_today` und `hydration_tracker.send_reminder`.

`hydration_tracker.get_day` liefert das Protokoll eines Tages als Antwort zurück, z. B. für eigene Auswertungen:

```yaml
action: hydration_tracker.get_day
data:
  config_entry_id: <ID>
  date: "2026-12-01"      # leer = heute
response_variable: tag
```

**Ereignisse für eigene Automationen:**
- `hydration_tracker_drink_logged` mit den Daten person, drink, amount, total, goal
- `hydration_tracker_reminder_sent`

Beispiel: Ein NFC-Tag an der Wasserflasche trägt 500 ml ein.

```yaml
triggers:
  - trigger: tag
    tag_id: wasserflasche
actions:
  - action: hydration_tracker.add_drink
    data:
      config_entry_id: <ID>
      amount: 500
```

---

## English

A Home Assistant integration that sends hydration reminders to your phone (with actionable buttons and a free-text reply), keeps a drink log per person, and ships its own dashboard card.

Install it via HACS as a custom repository or by copying `custom_components/hydration_tracker`. Then add it once per person under *Settings → Devices & services*. Use the card like this:

```yaml
type: custom:hydration-tracker-card
entity: sensor.anna_drunk_today
person: person.anna
```

Best placed in a *Sections* view with one section spanning all columns (`column_span` = `max_columns`) and `grid_options: {columns: full}` on the card.

Actions: `hydration_tracker.add_drink`, `undo_last`, `reset_today`, `send_reminder`, `get_day` (returns a day's log). Tap a day in the 14-day chart to see its log.
Events: `hydration_tracker_drink_logged`, `hydration_tracker_reminder_sent`.

License: MIT
