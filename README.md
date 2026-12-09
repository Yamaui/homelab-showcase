# Homelab Ansible

Bereitet Maschinen vor ("Fähigkeiten"), installiert aber keine fertigen Anwendungen.

## Einmalig auf dem Controller

```bash
cd ~/homelab-ansible
ansible-galaxy collection install -r requirements.yml --upgrade   # Erweiterungen
```

Geheimnisse (erst nötig für Backups/Datenbank-Passwörter):
```bash
openssl rand -base64 32 > ~/.vault_pass && chmod 600 ~/.vault_pass
cp inventory/group_vars/all/vault.yml.example inventory/group_vars/all/vault.yml
ansible-vault encrypt inventory/group_vars/all/vault.yml
# in ansible.cfg unter [defaults]:  vault_password_file = ~/.vault_pass
```

## Playbooks

| Playbook | Zweck |
|---|---|
| `playbooks/bootstrap.yml` | **Erster Lauf** auf einer neuen Maschine (als root): Benutzer, SSH-Key, sudo |
| `playbooks/site.yml` | **Alle weiteren Läufe**: Proxmox-Nodes, Basis, Fähigkeiten |

## Rollen

| Rolle | Gruppe im Inventar | Inhalt |
|---|---|---|
| `proxmox_base` | `proxmox_nodes` | No-Subscription-Repo, Basispakete, node_exporter, ZFS-RAM-Grenze |
| `proxmox_firewall` | `proxmox_nodes` | Datacenter-Firewall (cluster.fw) |
| `common` | alle Gäste | Updates, Pakete, Benutzer, sudo, Locale, Zeit, QEMU-Agent (VMs) |
| `hardening` | alle Gäste | SSH, Sicherheitsupdates, Log-Größe, sysctl (VMs), fail2ban (`public`) |
| `firewall` | alle Gäste | Proxmox-Firewall pro Gast + UFW (VMs); Ports kommen automatisch aus den Gruppen |
| `monitoring_agent` | alle Gäste | node_exporter (9100) + Ordner für eigene Metriken |
| `steamcmd` | `gameservers` | i386, steamcmd, Benutzer `steam`, `/srv/games` |
| `python_dev` | `python_dev` | Python, venv, pipx (uv, ruff), Build-Werkzeuge |
| `java` | `java` | Eclipse Temurin, mehrere Versionen parallel (`java_versions`), Standard + JAVA_HOME |
| `database_postgres` | `databases` | PostgreSQL 17 (de_DE.UTF-8), Exporter (9187), tägliche Dumps |
| `docker` | `docker_hosts` | Docker CE, Compose, Log-Begrenzung, optional cAdvisor (8080) |
| `webserver` | `webservers` | Caddy, Seiten über `webserver_sites` |
| `gpu_nvidia` | `gpu_hosts` | non-free, Header, DKMS, nouveau gesperrt – **ohne Treiber** |
| `gmod` | `gmod` | Garry's-Mod-Server (TTT), systemd + Update-Timer, Game-Panel-Lesezugang (siehe docs/gmod.md) |
| `tailscale` | `tailscale` | Tailscale-Client, Anmeldung per Vault-Schlüssel, Tags/Subnet-Router aus host_vars (siehe docs/tailscale.md) |
| `backup_client` | `backup_clients` | restic + täglicher Timer (aktiv sobald `restic_repository` gesetzt) |
| `log_shipper` | `log_shippers` | Grafana Alloy → Loki (aktiv sobald `loki_url` gesetzt) |
| `prometheus_targets` | `monitoring` | Ziel-Listen für Prometheus aus dem Inventar (file_sd) |
| `debian_nonfree`, `pve_file` | – | Hilfsrollen |

### Automatische Firewall-Freigaben
| Gruppe | Ports (aus dem Heimnetz) |
|---|---|
| `databases` | 5432, 9187 |
| `webservers` | 80, 443 |
| `docker_hosts` | 8080 |

Weitere Ports pro Maschine: `firewall_allow` in `host_vars/<name>.yml`.

## Neue Maschine einrichten

1. In Proxmox anlegen (Debian 13, ID = letzte IP-Stelle, DNS 192.168.1.1)
2. In `inventory/hosts.yml` eintragen: Standort-Gruppe mit IP + gewünschte Fähigkeits-Gruppen
3. `inventory/host_vars/<name>.yml` mit `proxmox_vmid` anlegen (Vorlage: `_beispiel.yml.example`)
4. Ausführen:
```bash
ansible-playbook playbooks/bootstrap.yml --limit <host>
ansible-playbook playbooks/site.yml --limit <host> --check --diff   # Probelauf
ansible-playbook playbooks/site.yml --limit <host>
git add . && git commit -m "<host> hinzugefügt"
```

Nur einen Teil ausführen: `--tags docker` (Tags: proxmox, base, steamcmd, python, java, postgres,
docker, webserver, gpu, vpn, backup, logs, monitoring).

**Hinweise**
- Nach `hardening` ist **kein root-Login per SSH** mehr möglich.
- Docker in LXC: `pct set <ID> --features nesting=1,keyctl=1`.
- VPN in LXC braucht `/dev/net/tun` (die Rolle zeigt die nötigen Zeilen an).
- Docker umgeht UFW bei veröffentlichten Ports – in VMs Ports bewusst nur an 127.0.0.1 binden
  oder über die Proxmox-Firewall regeln.
- Ein Probelauf (`--check`) auf einer **ganz neuen** Maschine kann bei Diensten meckern,
  die erst durch die Installation entstehen. Das ist normal.
