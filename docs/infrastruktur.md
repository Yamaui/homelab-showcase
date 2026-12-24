# Infrastruktur

> Automatisch erzeugt aus dem Ansible-Inventar (`scripts/infrastruktur.py`) – nicht von Hand ändern.
> Stand: 2026-12-24 · a2e5f47

| Nodes | Gäste | davon VMs | davon LXCs | von außen erreichbar | Fähigkeiten im Einsatz |
|---|---|---|---|---|---|
| 2 | 14 | 4 | 10 | 6 | 17 |

## Überblick

```mermaid
flowchart TB
    internet(("Internet"))
    n_vps["vps"]:::extern
    internet --> n_vps
    subgraph cluster["Proxmox-Cluster"]
        direction TB
        subgraph n_pve02_box["Node pve02"]
            direction LR
            n_pve02_hw["pve02<br/>i9-13900K · 64 GB RAM · 7 HDDs (Backups)"]:::hw
            n_ttt["ttt<br/>VM 190"]:::oeff
            n_immich["immich<br/>VM 191"]:::oeff
        end
        subgraph n_pve01_box["Node pve01"]
            direction LR
            n_pve01_hw["pve01<br/>Intel NUC · 16 GB RAM"]:::hw
            n_proxy["proxy<br/>LXC 162"]:::lxc
            n_ansible["ansible<br/>LXC 163"]:::lxc
            n_tsrouter["tsrouter<br/>LXC 164"]:::lxc
            n_panel["panel<br/>LXC 165"]:::lxc
            n_goodwe["goodwe<br/>LXC 171"]:::lxc
            n_vault["vault<br/>VM 172"]:::oeff
            n_prometheus["prometheus<br/>LXC 173"]:::lxc
            n_grafana["grafana<br/>VM 174"]:::oeff
            n_adguard["adguard<br/>LXC 175"]:::lxc
            n_gitea["gitea<br/>LXC 176"]:::lxc
            n_siedler["siedler<br/>LXC 177"]:::oeff
            n_elementar["elementar<br/>LXC 178"]:::oeff
        end
    end
    n_pve01_hw --- n_proxy
    n_pve01_hw --- n_ansible
    n_pve01_hw --- n_tsrouter
    n_pve01_hw --- n_panel
    n_pve01_hw --- n_goodwe
    n_pve01_hw --- n_vault
    n_pve01_hw --- n_prometheus
    n_pve01_hw --- n_grafana
    n_pve01_hw --- n_adguard
    n_pve01_hw --- n_gitea
    n_pve01_hw --- n_siedler
    n_pve01_hw --- n_elementar
    n_pve02_hw --- n_ttt
    n_pve02_hw --- n_immich
    n_vps -. Tailscale .-> cluster
    classDef vm fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef lxc fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef oeff fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    classDef extern fill:#f3f4f6,stroke:#6b7280,color:#111827
    classDef unbekannt fill:#fff,stroke:#9ca3af,color:#374151
    classDef hw fill:#334155,stroke:#0f172a,color:#ffffff
    classDef leer fill:#fff,stroke:#d1d5db,color:#9ca3af,stroke-dasharray:4 4
    style cluster fill:#fafafa,stroke:#9ca3af
    style n_pve01_box fill:#ffffff,stroke:#d1d5db
    style n_pve02_box fill:#ffffff,stroke:#d1d5db
```

Blau = VM · Grün = LXC · Orange = von außen erreichbar (über den VPS, per Tailscale) · Grau = außerhalb von Proxmox

## pve01 – Intel NUC · 16 GB RAM

| Gast | Typ | ID | Fähigkeiten |
|---|---|---|---|
| **proxy** | LXC | 162 | `intern_proxy` |
| **ansible** | LXC | 163 | `databases`, `tailscale` |
| **tsrouter** | LXC | 164 | `tailscale` |
| **panel** | LXC | 165 | `game_panel` |
| **goodwe** | LXC | 171 | `databases`, `pv_logger`, `python_dev` |
| **vault** (öffentlich) | VM | 172 | `tailscale`, `vaultwarden` |
| **prometheus** | LXC | 173 | `monitoring`, `tailscale` |
| **grafana** (öffentlich) | VM | 174 | `grafana_server`, `tailscale` |
| **adguard** | LXC | 175 | `dns`, `tailscale` |
| **gitea** | LXC | 176 | `git` |
| **siedler** (öffentlich) | LXC | 177 | `siedler_server`, `tailscale` |
| **elementar** (öffentlich) | LXC | 178 | `elementar_server`, `tailscale` |

## pve02 – i9-13900K · 64 GB RAM · 7 HDDs (Backups)

| Gast | Typ | ID | Fähigkeiten |
|---|---|---|---|
| **ttt** (öffentlich) | VM | 190 | `gmod`, `tailscale` |
| **immich** (öffentlich) | VM | 191 | `immich_server`, `tailscale` |

## Außerhalb von Proxmox

| Gast | Typ | ID | Fähigkeiten |
|---|---|---|---|
| **vps** | extern | – | `edge`, `public`, `tailscale` |

## Fähigkeiten (Ansible-Gruppen)

| Gruppe | Beschreibung | Maschinen |
|---|---|---|
| `databases` | PostgreSQL + Exporter + tägliche Dumps | ansible, goodwe |
| `dns` | AdGuard Home (DNS-Filter) | adguard |
| `edge` | VPS: Caddy + Portweiterleitung | vps |
| `elementar_server` | elementar (Auto-Battler), öffentlich über den VPS | elementar |
| `game_panel` | Game-Panel (liest die Spieleserver, nur Heimnetz) | panel |
| `git` | Gitea (Git-Server, nur intern) | gitea |
| `gmod` | Garry's-Mod-Server (TTT) inkl. Game-Panel-Lesezugang | ttt |
| `grafana_server` | Grafana (öffentlich über den VPS) | grafana |
| `immich_server` | Immich (Fotos), öffentlich über den VPS | immich |
| `intern_proxy` | Interner Reverse-Proxy | proxy |
| `monitoring` | Prometheus-Server: bekommt die Ziel-Listen | prometheus |
| `public` | aus dem Internet erreichbar -> fail2ban | vps |
| `pv_logger` | GoodWe-Logger + Wetter | goodwe |
| `python_dev` | Python, venv, pipx, Build-Werkzeuge | goodwe |
| `siedler_server` | Siedler (Brettspiel), öffentlich über den VPS | siedler |
| `tailscale` | Tailscale (Tags + Optionen in host_vars) | adguard, ansible, elementar, grafana, immich, prometheus, siedler, tsrouter, ttt, vault, vps |
| `vaultwarden` | Vaultwarden (Docker) + tägliche Sicherung | vault |
