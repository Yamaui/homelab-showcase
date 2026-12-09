# Garry's-Mod-Server (TTT)

| | |
|---|---|
| Maschine | VM `gmod`, 192.168.1.190, ID 190, pve02 |
| Ordner | `/srv/games/gmod` (Benutzer `steam`) |
| Dienst | `systemctl status gmod` / `journalctl -u gmod` |
| Konsole/Log | `/srv/games/gmod/garrysmod/console.log` (-condebug, taeglich rotiert) |
| Update | Timer `gmod-update.timer`, taeglich 05:00 (stoppen, steamcmd, starten) |
| Einstellungen | `roles/gmod/defaults/main.yml`, Abweichungen in `inventory/host_vars/gmod.yml` |
| Geheimnisse | Vault: `vault_gmod_rcon_password`, optional `vault_gmod_gslt` |
| RCON-Datei | `/etc/gmod/rcon.cfg` (root:steam 0640), im cfg-Ordner nur verlinkt |

## Uebernahme vom alten AMP-Server
`files/gmod/` enthaelt ULX/ULib (Raenge, Admins) und `cfg/server.vdf` (Addon-Einstellungen).
Wird nur kopiert, wenn die Datei auf dem Server noch fehlt - Aenderungen im Spiel bleiben erhalten.

## Game-Panel (spaeter)
- Benutzer `gamepanel-ro`: nur SFTP, nur lesen (`internal-sftp -R`), nur mit Schluessel.
- Schluessel: `gamepanel_ro_pubkey: "ssh-ed25519 ..."` in host_vars -> landet in
  `/etc/ssh/authorized_keys/gamepanel-ro` (root:root **0644**, nicht 0600).
- RCON fuer das Panel freigeben (host_vars/gmod.yml):
  ```yaml
  firewall_allow:
    - { port: 27015, proto: tcp, source: "192.168.1.<panel>", comment: "RCON Game-Panel" }
  ```

## Netzwerk
- UDP 27015 aus dem Heimnetz und aus dem Tailnet (VPS leitet per nftables weiter).
- Tailscale-Tag `tag:gmod`: der VPS darf nur UDP 27015, kein SSH, kein RCON.
