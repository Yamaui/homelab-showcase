# Siedler (Hex-Brettspiel)

| | |
|---|---|
| Maschine | LXC `siedler`, ID 177, 192.168.1.177, pve01 |
| Code | Gitea `admin/siedler` (CI: pytest bei jedem Push) |
| Erreichbar | öffentlich `https://siedler.example.org` (VPS-Caddy → Tailnet), intern `http://siedler.home` |
| Aufbau | Caddy `:80` → Frontend (statisch) + `/game/*` und `/health` → uvicorn `127.0.0.1:8000` |
| Dienst | `siedler.service` als Benutzer `siedler`, schreibt nur nach `/var/lib/siedler` |
| Spielstände | `/var/lib/siedler/snapshots/*.json`, werden beim Start geladen |
| Ansible | Gruppe `siedler_server`, Rolle `siedler`, Tag `siedler` |

## Ablauf beim Ausrollen

1. Der Controller holt `admin/siedler` per SSH aus Gitea (`~/.cache/siedler-src`).
2. `git archive` packt genau den eingecheckten Stand, ohne `.git`.
3. Auf der Maschine landet er unter `/opt/siedler/releases/<commit>`. `current` zeigt auf den neuen Stand, und das Backend startet neu.
4. Die letzten 3 Stände bleiben liegen. **Zurückrollen:** `siedler_version: <commit>` in `host_vars/siedler.yml` setzen und ausrollen.

## Änderungen am Spiel

```bash
cd ~/siedler
# ... ändern ...
git add -A && git commit -m "..." && git push      # CI läuft in Gitea
```
Danach Semaphore **Homelab ausrollen**, Limit `siedler`, Tags `siedler`.

## Hinweise

- Port 8000 ist nur lokal erreichbar. Von außen gibt es nur Caddy auf Port 80, und den nur im Heimnetz bzw. Tailnet.
- Startet `siedler.service` im LXC nicht und meldet `Failed to set up mount namespacing`, fehlt dem Container `nesting=1`. Abhilfe auf dem Node: `pct set 177 --features nesting=1`, danach den Container neu starten.
- Spielstände gehören nicht ins Repo (`.gitignore`). Sie werden mit den Backups gesichert, sobald die Backup-Maschine läuft.
