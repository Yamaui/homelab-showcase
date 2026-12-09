# Monitoring (Prometheus + Grafana)

| Maschine | Art | IP | Rolle |
|---|---|---|---|
| `prometheus` | LXC 173 (pve01) | 192.168.1.173 | Prometheus, pve-exporter, Ziel-Listen |
| `grafana` | VM 174 (pve01) | 192.168.1.174 | Grafana, oeffentlich als grafana.example.org |

## Datenfluss
- node_exporter (9100) auf allen Gaesten und Proxmox-Nodes (Rollen monitoring_agent / proxmox_base)
- postgres_exporter (9187) auf allen `databases`
- Proxmox-API ueber pve-exporter (lokal 127.0.0.1:9221) mit API-Token `prometheus@pve!monitoring`,
  Rolle PVEAuditor (nur lesend). Das Token legt Ansible selbst an; es steht nur in
  `/etc/prometheus/pve.yml` auf `prometheus`. Neues Token: Datei loeschen, Rolle erneut ausrollen.
- Ziel-Listen erzeugt `prometheus_targets` aus dem Inventar -> neue Maschine = automatisch ueberwacht
  (nach "Homelab ausrollen" mit Tags `monitoring`). Maschinen in `extern` (VPS) fehlen bewusst.

## Erreichbarkeit (Blackbox)
- `prometheus-blackbox-exporter` auf `prometheus` (nur 127.0.0.1:9115)
- Job `blackbox_https`: alle aktivierten `edge_sites` als https://<host>/ - der echte Weg von aussen
  (DNS -> VPS -> Caddy -> Tailnet). Misst Antwort, Dauer, Zertifikat (`probe_ssl_earliest_cert_expiry`).
- Job `blackbox_dns`: AdGuard (Gruppe dns) muss `example.org` beantworten.
- GMod (UDP/A2S) prueft das Game-Panel, nicht Blackbox.

## Grafana
- Login Pflicht, keine Registrierung. Admin: `admin`, Passwort `vault_grafana_admin_password`.
  Passwort aendern: im Vault aendern und ausrollen (die Rolle setzt es per Grafana-CLI nach).
- Datenquellen sind provisioniert (in der Oberflaeche nicht aenderbar):
  - Prometheus (UID `prometheus`)
  - PV (GoodWe) (UID `bfp4dth5ynxmof`, Benutzer `grafana_ro`, nur lesend, `vault_grafana_pv_password`)
- Dashboards: Node Exporter Full (1860), Proxmox (10347) von grafana.com;
  eigene JSON unter `files/grafana/dashboards/<Ordner>/`.
- Cookies nur ueber HTTPS: Anmelden ueber https://grafana.example.org, auch von zu Hause.

## Spaeter
- VPS-Metriken: Prometheus ins Tailnet (`tag:monitoring`, Grant auf `tag:vps` tcp:9100)
- Loki + Alloy (Rolle log_shipper) fuer Logs
