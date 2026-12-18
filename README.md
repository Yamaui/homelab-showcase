# Homelab as Code

Mein privates Homelab, vollständig mit **Ansible** beschrieben und über **Semaphore** ausgerollt:
ein Proxmox-Cluster mit rund einem Dutzend VMs und LXC-Containern, Monitoring, eigenem Git-Server mit CI,
abgesichertem Zugang aus dem Internet und einer nächtlichen Prüfung, ob die Maschinen noch dem Code entsprechen.

> *English:* My personal homelab as code – Proxmox cluster, Ansible + Semaphore, Prometheus/Grafana,
> Tailscale, self-hosted Gitea with CI, nightly drift detection. This is an automatically sanitized
> copy of my private repository.

---

## Architektur

Alle Maschinen je Node mit Typ, ID und Fähigkeiten: [docs/infrastruktur.md](docs/infrastruktur.md)

```mermaid
flowchart LR
    Internet((Internet)) --> VPS

    subgraph VPS["VPS (Debian 13)"]
        Caddy["Caddy<br/>HTTPS, Subdomains"]
        NFT["nftables<br/>UDP-Weiterleitung"]
    end

    VPS -- "Tailscale<br/>(Tags + Grants)" --> Dienste

    subgraph Homelab["Proxmox-Cluster"]
        Dienste["Öffentliche Dienste<br/>Vaultwarden · Grafana · Game-Server"]
        Intern["Interne Dienste<br/>Gitea · AdGuard · Prometheus · PV-Logger"]
        Controller["Controller<br/>Ansible · Semaphore"]
    end

    Controller -- "SSH (Ansible)" --> Dienste
    Controller -- "SSH (Ansible)" --> Intern
    Controller -- "nur über Tailscale" --> VPS
```

| Ebene | Umsetzung |
|---|---|
| Virtualisierung | Proxmox VE (Cluster), VMs aus Cloud-Init-Vorlage, LXC für kleine Dienste |
| Konfiguration | Ansible (28 Rollen), Semaphore als Oberfläche, Vault für Geheimnisse |
| Netz | Tailscale mit Tags/Grants (Least Privilege), Subnet-Router, AdGuard Home als DNS für Heimnetz und Tailnet |
| Eingang aus dem Internet | VPS mit Caddy (HTTPS je Subdomain) und nftables (Spiele-UDP), Verwaltung des VPS nur über Tailscale |
| Monitoring | Prometheus, Grafana, node_exporter, Proxmox-Exporter, Blackbox (Erreichbarkeit von außen, Zertifikate) |
| Code & CI | Gitea (nur intern), Gitea Actions mit eigenem Runner: Syntax-Check + ansible-lint bei jedem Push |
| Betrieb | Nächtliche Drift-Prüfung (`--check --diff`), Deploy-Keys nur lesend, automatische Bereinigung dieses Showcases |

---

## Arbeitsablauf

```mermaid
flowchart LR
    A["Änderung<br/>am Controller"] --> B["git push<br/>→ Gitea"]
    B --> C{"Gitea Actions<br/>Syntax + ansible-lint"}
    C -- "✗" --> A
    C -- "✓" --> D["Semaphore<br/>Ausrollen"]
    D --> E["Nachts<br/>Drift-Prüfung"]
    E -- "Abweichung" --> A
    B --> F["Showcase-Job<br/>bereinigt → GitHub"]
```

Semaphore holt den Code ausschließlich aus Gitea (Deploy-Key, nur lesen). Was nicht gepusht ist, wird nicht ausgerollt.

---

## Was dieses Repo zeigt

**Infrastruktur und Automatisierung**
- Neue Maschine in wenigen Schritten: Skript fragt Name, Rolle, Größe, Tailscale-Tags ab → Inventar → VM aus Vorlage → Bootstrap → Ausrollen
- Rollen sind idempotent – ein Lauf im Check-Modus meldet auf allen Hosts `changed=0`; jede Abweichung ist echte Drift
- Firewall-Regeln ergeben sich aus den Gruppen eines Hosts (UFW + Proxmox-Firewall)

**Sicherheit**
- SSH zum VPS nur über Tailscale; öffentlich sind nur 80/443 und der Spiele-Port
- Tailscale-Policy mit Tags und Grants, inklusive Tests (`deny` für alles, was nicht gebraucht wird)
- Geheimnisse in Ansible Vault oder einmalig auf dem Zielhost erzeugt; nie im Repo, nie in der CI
- Nur-Lese-Zugänge wo möglich: Proxmox-API (`PVEAuditor`), Datenbank (`pg_read_all_data`), SFTP (`internal-sftp -R`), Deploy-Keys

**Monitoring und Daten**
- Prometheus findet neue Hosts automatisch über das Inventar (file_sd)
- Blackbox-Prüfung der öffentlichen Seiten auf dem echten Weg von außen (DNS → VPS → Caddy → Tailnet)
- PV-Anlage und Wallbox: eigener Logger (Python) in TimescaleDB, Wetter mit Prognose, Grafana-Dashboard als Code

**Eigenentwicklung**
- Web-Panel für Spieleserver (Python/FastAPI, separates Repo): Status, Spieler, Mods, Logs, Hardware über SSH/SFTP (nur lesend), A2S und RCON

---

## Aufbau

```
playbooks/
  site.yml          alle Maschinen (Proxmox-Nodes, Basis, Dienste)
  bootstrap.yml     erster Lauf auf einer neuen Maschine
  vm-anlegen.yml    VM aus Cloud-Init-Vorlage klonen
roles/              eine Rolle pro Fähigkeit bzw. Dienst
scripts/            Hilfsskripte (siehe unten)
docs/               Betriebsdoku je Dienst
.gitea/workflows/   CI (Syntax-Check, ansible-lint)
```

### Rollen

| Bereich | Rollen |
|---|---|
| Proxmox | `proxmox_base`, `proxmox_firewall` |
| Grundlage aller Gäste | `common`, `hardening`, `firewall`, `monitoring_agent`, `debian_nonfree` |
| Netz | `tailscale`, `edge` (Caddy + nftables auf dem VPS), `adguard` |
| Monitoring | `prometheus`, `prometheus_targets`, `grafana` |
| Code & CI | `gitea`, `gitea_runner` |
| Dienste | `vaultwarden`, `immich`, `siedler`, `pv_logger`, `gmod`, `steamcmd`, `game_panel`, `webserver` |
| Bausteine | `docker`, `database_postgres`, `python_dev`, `java`, `gpu_nvidia` |
| In Vorbereitung | `backup_client` (restic), `log_shipper` (Alloy → Loki) |

### Hilfsskripte

| Skript | Läuft auf | Zweck |
|---|---|---|
| `scripts/neue-maschine.py` | Controller | Nimmt eine neue Maschine ins Inventar auf: fragt Standort, IP, Fähigkeiten und Tailscale-Tags ab, schreibt `hosts.yml` und `host_vars` (Kommentare bleiben erhalten), prüft das Ergebnis mit `ansible-inventory`, holt den SSH-Host-Key und committet |
| `scripts/neue-vm.sh` | Proxmox-Node | Legt interaktiv eine Debian-13-VM aus dem Cloud-Image an: Name, IP/VM-ID (clusterweit geprüft), Kerne, RAM, Systemplatte und beliebig viele Zusatzplatten mit Auswahl des Speichers samt freiem Platz und Warnung ab 85 % Füllstand |

Die bereinigte Fassung dieses Repos erzeugt ein drittes Skript bei jedem Push automatisch (Gitea Action). Es nimmt nur freigegebene Pfade mit, ersetzt interne Adressen und Namen und bricht ab, wenn danach noch etwas Verdächtiges übrig ist. Das Skript selbst bleibt intern, weil es die Ersetzungsliste enthält.

---

## Hinweise

- **Bereinigte Fassung:** Dieses Repo wird bei jedem Push automatisch aus meinem privaten Repo erzeugt.
  Inventar, Host-Dateien und Vault fehlen; interne Adressen, Domains und Namen sind ersetzt
  (`192.168.1.x`, `example.org`, `admin`). Das Bereinigungsskript bricht ab, wenn danach noch Internes übrig ist.
- Lauffähig ist es deshalb nicht ohne eigenes Inventar – es geht ums Zeigen, nicht ums Nachbauen.
- Kommentare und Task-Namen sind auf Deutsch.
