# Game-Panel (LXC `panel`, 192.168.1.165)

Lesendes Web-Panel aus dem Repo `Yamaui/game-panel`. Nur im Heimnetz (unterwegs ueber Tailscale/tsrouter):
**http://192.168.1.165:8080**

| | |
|---|---|
| Code | `/opt/gamepanel/src` (git), venv `/opt/gamepanel/venv` |
| Konfiguration | `/etc/gamepanel/config.yaml` (aus Ansible), Schluessel `/etc/gamepanel/keys/` |
| Daten | `/var/lib/gamepanel/gamepanel.db` (Server-Eintraege inkl. RCON-Passwort) |
| Dienst | `systemctl status gamepanel`, `journalctl -u gamepanel` |
| Update | `gamepanel_version` (Branch/Tag) aendern -> "Homelab ausrollen", Tags `game_panel` |

## Geheimnisse (Vault)
```bash
openssl rand -base64 48 | tr -d '\n'; echo          # -> vault_gamepanel_secret_key
python3 -c 'import getpass,hashlib,secrets;p=getpass.getpass("Panel-Passwort: ");s=secrets.token_hex(16);print("pbkdf2_sha256$240000$%s$%s"%(s,hashlib.pbkdf2_hmac("sha256",p.encode(),bytes.fromhex(s),240000).hex()))'
                                                     # -> vault_gamepanel_password_hash
```

## Zusammenspiel mit den Spiele-VMs
1. Rolle `game_panel` erzeugt den SSH-Schluessel und legt den oeffentlichen Teil unter
   `files/gamepanel/panel_ed25519.pub` auf dem Controller ab (committen!).
2. Rolle `gmod` traegt ihn auf der Spiele-VM fuer `gamepanel-ro` ein (nur SFTP, nur lesen).
3. RCON (TCP 27015) ist auf der Spiele-VM nur von `panel` erlaubt (`group_vars/gmod.yml`).

## Server im Panel anlegen (GMod)
| Feld | Wert |
|---|---|
| Adresse | 192.168.1.190 |
| Zugriff | ssh, Benutzer `gamepanel-ro` |
| Log | `garrysmod/console.log` |
| Query-/RCON-Port | 27015 |
| RCON-Passwort | aus dem Vault (`vault_gmod_rcon_password`) |

## Intranet: Datenquellen (Portal Etappe 2)

| Kachel | Quelle | Zugang |
|---|---|---|
| PV jetzt, Wetter jetzt | PV-Datenbank auf goodwe | Benutzer `portal_ro` (pg_read_all_data), Passwort `vault_portal_pv_password` |
| Proxmox-Nodes, VMs & Container | Prometheus (pve-exporter, node_exporter, Job `blackbox_icmp`) | ohne Login, Heimnetz |
| Tailscale | Timer `gamepanel-tailscale` -> `/var/lib/gamepanel/tailscale.json` | OAuth-Client nur Devices -> Core -> Read, `vault_portal_tailscale_secret` |

Das Panel selbst darf nicht ins Internet (`IPAddressDeny=any`). Die Tailscale-Geraeteliste
holt deshalb ein eigener Dienst; das Secret steht nur in `/etc/gamepanel/tailscale.env`
(root, 0600).

Pruefen:

```bash
systemctl list-timers gamepanel-tailscale.timer
journalctl -u gamepanel-tailscale -n 20
```

Ping: Die Rolle `prometheus` pingt jede Maschine aus dem Inventar (Job `blackbox_icmp`,
Labels `host` und `vmid`). Ausnehmen: `prometheus_blackbox_icmp_exclude: [name]`.

## Intranet: Monitoring, Infrastruktur, Werkzeuge (Portal Etappe 3)

| Seite | Kachel | Quelle |
|---|---|---|
| Monitoring | Oeffentliche Dienste, Speicherplatz, Arbeitsspeicher, Ausfaelle | Prometheus (Blackbox, node_exporter, pve-exporter) |
| Infrastruktur | AdGuard | Timer `adguard-metriken` auf dem AdGuard-Host -> node_exporter -> Prometheus |
| Infrastruktur | Tailscale | Datei des Timers `gamepanel-tailscale`, Weiterleitungen aus `edge_sites`/`edge_forwards` |
| Werkzeuge | Gitea, Betriebsdoku | Gitea-API, Token `vault_portal_gitea_token` (nur repository: Lesen) |

Das AdGuard-Passwort bleibt auf dem AdGuard-Host (`/etc/adguard-metriken.json`, root 0600).
Pruefen: `journalctl -u adguard-metriken -n 20`, Werte: `cat /var/lib/prometheus/node-exporter/adguard.prom`.
