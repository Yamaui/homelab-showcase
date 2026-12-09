# Gitea

LXC `gitea` (ID 176, 192.168.1.176, pve01), Gruppe `git`, Rolle `gitea`. Nur intern
(Heimnetz; unterwegs ueber Tailscale -> tsrouter). Version: `gitea_version` in der Rolle.

| | |
|---|---|
| Oberflaeche | http://192.168.1.176:3000 (spaeter http://gitea.home:3000) |
| Git ueber SSH | `ssh://git@192.168.1.176:2222/<benutzer>/<repo>.git` (eingebauter SSH-Server) |
| Admin | `admin`, Passwort `vault_gitea_admin_password` |
| Daten | `/var/lib/gitea` (SQLite `data/gitea.db`, Repos `data/gitea-repositories`) |

Keine Registrierung, ohne Login nichts sichtbar, neue Repos privat, kein Gravatar/OpenID/Mail.
Geheimnisse (SECRET_KEY, Tokens) erzeugt die Rolle einmal auf dem Host unter `/etc/gitea/`.

## homelab-ansible in Gitea
- Controller: Remote `gitea`, nach jedem Commit `git push` (Semaphore sieht nur, was in Gitea liegt).
- Semaphore: Repository-URL `ssh://git@192.168.1.176:2222/admin/homelab-ansible.git`,
  Schluessel im Key Store; in Gitea als Deploy-Key (nur lesen) am Repo eingetragen.

## Update
`gitea_version` erhoehen, ausrollen (Limit gitea, Tags gitea). Die alte Binary bleibt als Rueckweg liegen.

## CI (Gitea Actions)
- Rolle `gitea_runner`: Gitea Runner im Host-Modus auf `gitea` (kein Docker), Label `debian-13`,
  Werkzeuge in `/opt/ansible-ci` (ansible-core, ansible-lint). Registrierung einmalig automatisch.
- Workflow `.gitea/workflows/pruefen.yml`: Syntax-Check aller Playbooks + ansible-lint bei jedem Push.
- Das echte Vault-Passwort liegt nicht auf dem Runner; die Pruefungen brauchen es nicht.
- Ergebnis: im Repo unter "Actions" bzw. Haken/Kreuz neben jedem Commit.

## GitHub
- `game-panel`: fuehrend in Gitea, Push-Spiegel nach github.com/Yamaui/game-panel (bei jedem Commit).
- `homelab-showcase`: `.gitea/workflows/showcase.yml` erzeugt mit `scripts/showcase.py` eine bereinigte
  Fassung (ohne Inventar/files/Vault, interne Adressen und Namen ersetzt) und schiebt sie nach
  github.com/Yamaui/homelab-showcase. Secret `SHOWCASE_TOKEN` im Repo (Einstellungen -> Actions -> Secrets).
  Findet das Skript nach dem Ersetzen noch Internes, bricht es ab und schiebt nichts.
