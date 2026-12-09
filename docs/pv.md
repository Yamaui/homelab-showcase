# PV-Anlage (GoodWe GW10K-ET)

Host `goodwe` (LXC 171), Rolle `pv_logger` (Gruppe `pv_logger`), Datenbank `pv` (TimescaleDB).

## Dienste
| Dienst | Was |
|---|---|
| `pv-logger.service` | liest den Wechselrichter (192.168.1.84) alle 120 s, schreibt `inverter_data` |
| `pv-wallbox.service` | GoodWe-Wallbox HCA G2 (192.168.1.99) per Modbus TCP alle 30 s -> `wallbox_data` |
| `pv-wetter.timer` | stuendlich Open-Meteo (Ist 2 Tage + Prognose 2 Tage) -> `weather_data` (Upsert) |

Programm unter `/opt/pv-logger`, Benutzer `pvlogger`, DB-Zugang `/etc/pv-logger/db.env` (Vault: `vault_postgres_passwords.pv_user`).
Der alte `goodwe.service` (Skript im Home) wird gestoppt und deaktiviert; Dateien bleiben liegen.

## Spalten in inverter_data
Die Zuordnung Spalte -> Sensor steht in `roles/pv_logger/defaults/main.yml` (`pv_logger_columns`).
Neue Zeile dort = neue Spalte (ADD COLUMN IF NOT EXISTS) + wird ab dem naechsten Lauf geschrieben.

| Spalte | Sensor | Hinweis |
|---|---|---|
| `meter_power_w` | `meter_active_power_total` | **Hausanschluss** (Smart Meter): + Einspeisung, - Bezug |
| `house_power_w` | `house_consumption` | Hausverbrauch |
| `grid_power_w` | `pgrid` | nur Wechselrichter-AC, **nicht** der Netzanschluss (alte Spalte) |
| `battery_power_w` | `pbattery1` | + entladen, - laden |
| `e_*_total_kwh` | Zaehlerstaende | PV, Verbrauch, Bezug, Einspeisung, Batterie laden/entladen; 0 -> NULL |

Energie = Zaehlerstand-Differenz (max - min) je Tag/Monat/Jahr, nicht mehr hochgerechnete Leistung.
Zaehlerstaende gibt es erst ab der Umstellung (Dez 2026); aeltere Tage haben dort keine kWh-Werte.

## Dashboard
`files/grafana/dashboards/PV/pv.json` (erzeugt, UID `pv-goodwe`): Jetzt, Tagesverlauf mit Wetter/Prognose,
Energie Heute/Monat/Jahr, Energie und Quoten pro Tag (30 Tage). Aenderungen im Repo, nicht in Grafana.

## Wallbox (GoodWe GW22K-HCA-20, HCA G2)
- Modbus TCP Port 502, Einheit 247, in SolarGo unter Kommunikation -> Wallbox aktiv.
  Nur 2 Sitzungen gleichzeitig (SEMS-Cloud + pv-wallbox) - nichts Drittes anbinden.
- IP in `inventory/host_vars/goodwe.yml`: `pv_wallbox_ip` (leer = Dienst aus). In der FritzBox fest vergeben.
- Register nach github.com/ondrej111/goodwe-ev-modbus (nicht vom Hersteller bestaetigt), Spannungen geprueft.
- Energie: `e_total_kwh` selbst gezaehlt (Leistung x Zeit, Trapez; Luecken > 90 s werden nicht hochgerechnet).
  Die Geraetezaehler (`e_device_*`) liefern erst ab Firmware V6 Werte, vorher NULL.
- Die Wallbox haengt hinter dem Smart Meter: `house_power_w` enthaelt das Laden;
  "Haus ohne Auto" = Haus - Wallbox. PV-Anteil am Laden: Netzbezug im selben 2-min-Fenster zaehlt zuerst fuers Auto.
