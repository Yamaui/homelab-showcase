# Immich (Fotos und Videos)

| | |
|---|---|
| Maschine | VM `immich`, ID 191, 192.168.1.191, pve02 |
| Größe | 4 Kerne, 12 GB RAM, 4 GB Swap, System 32 GB (`ssd-data`), Daten 300 GB (`ssd-bulk`, scsi1) |
| Software | Immich per Docker Compose, Version fest in `roles/immich/defaults/main.yml` |
| Erreichbar | intern `http://192.168.1.191:2283`, öffentlich `https://immich.example.org` (Caddy auf dem VPS → Tailnet) |
| Daten | `/srv/immich` (eigene Platte, Label `immich-data`): `library/` Fotos + Vorschaubilder + DB-Dumps, `postgres/` Datenbank |
| Ansible | Gruppe `immich`, Rolle `immich` (zieht `docker` mit), Tag `immich` |

## Neu aufsetzen

1. VM auf pve02 anlegen (`neue-vm.sh` oder `playbooks/vm-anlegen.yml`) – mit zweiter Platte als scsi1.
2. `scripts/neue-maschine.py`: Standort `node2_13900k`, Gruppe `immich`, Tailscale-Tag `tag:web`.
3. Semaphore **Homelab ausrollen**, Limit `immich`.
4. Danach **Homelab ausrollen**, Limit `vps`, Tags `edge` (Caddy-Eintrag) und Limit `monitoring` (Blackbox-Ziel).

Die Datenplatte wird beim ersten Lauf nur formatiert, wenn sie leer ist. Eine Platte mit Dateisystem fasst Ansible nicht an.

## Erster Start

1. `http://192.168.1.191:2283` öffnen und das **Admin-Konto** anlegen. Der erste Benutzer wird automatisch Admin.
2. **Administration → Einstellungen → Server → Externe Domain:** `https://immich.example.org` (für Freigabe-Links).
3. **Administration → Benutzer:** Konten für die Familie anlegen. Eine Selbstregistrierung gibt es nicht.
4. Passwörter in Vaultwarden ablegen.
5. Handy-App: Server-Adresse `https://immich.example.org`, Sicherung aktivieren.

## Updates

1. Release-Notes lesen: https://github.com/immich-app/immich/releases. Bei einem Major-Sprung (v3 → v4) unbedingt den Migrationsartikel beachten.
2. In der `docker-compose.yml` des neuen Releases prüfen, ob sich die Images von Postgres oder Valkey geändert haben.
3. `immich_version` (und bei Bedarf `immich_postgres_image` / `immich_valkey_image`) anpassen, committen, pushen.
4. **Homelab ausrollen**, Limit `immich`, Tags `immich`.

## Datenbank-Passwort

Wird beim ersten Lauf auf der VM erzeugt (`/opt/immich/.db_password`, nur root) und landet nicht im Vault. Die Datenbank ist nur im Compose-Netz erreichbar.

## Datensicherung

Immich legt selbst täglich einen Datenbank-Dump unter `/srv/immich/library/backups` an. Für eine vollständige Sicherung braucht es `/srv/immich/library` komplett (Originale + Dumps). Das kommt mit der Backup-Maschine (restic).

**Bis dahin ist Immich nur eine Kopie:** Originale auf den Handys nicht löschen und „Speicher freigeben“ in der App nicht verwenden.

## Große Uploads (Stabilität)

Nach einem großen Upload (Dez 2026: ~100 GB auf einmal) verarbeitet Immich alles gleichzeitig: Vorschaubilder, Gesichtserkennung, Smart Search, Videos. Mit 8 GB RAM und ohne Swap ist die VM damals eingefroren. Der Kernel hat ständig Programmcode neu von der Platte gelesen (Thrashing), und nicht einmal SSH hat noch geantwortet.

Seitdem gilt:
- 12 GB RAM
- 4 GB Swap mit `vm.swappiness=10`, er wird also nur im Notfall genutzt
- Speichergrenze pro Container (`immich_server_mem_limit`, `immich_ml_mem_limit`, je 4 GB). Überschreitet ein Container seine Grenze, startet Docker nur diesen Container neu, die VM bleibt erreichbar.

Hängt es trotzdem: In Immich unter **Administration → Jobs** die Gleichzeitigkeit von Smart Search, Gesichtserkennung und Video-Transcoding auf 1 senken.

## Platte vergrößern

```bash
# auf pve02
qm disk resize 191 scsi1 +100G
# auf der VM
sudo resize2fs /dev/disk/by-id/scsi-0QEMU_QEMU_HARDDISK_drive-scsi1
```
