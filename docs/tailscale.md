# Tailscale im Homelab

## Aufbau
```
Internet -> VPS -+- Caddy (443, nach Hostname) -> Tailscale -> Vaultwarden-VM / Siedler-VM   (tag:web)
                 +- nftables (UDP 27015)       -> Tailscale -> GMod-VM                       (tag:gmod)
Admin -> Tailscale -> Subnet-Router-LXC (tag:router) -> Heimnetz 192.168.1.0/24
```
Tailscale nur auf oeffentlich erreichbaren VMs, dem VPS und dem Subnet-Router.
Wer was darf, regelt `docs/tailscale-policy.hujson` (in der Admin-Konsole einfuegen).

## Einmalig
1. Policy einfuegen (Access controls -> JSON editor). Zuerst, sonst gibt es die Tags noch nicht.
2. OAuth-Client anlegen (Settings -> OAuth clients bzw. Trust credentials):
   Scope **Auth Keys (Write)**, Tags `tag:vps tag:gmod tag:web tag:router`.
   Das Secret (`tskey-client-...`) laeuft nicht ab und wird nur einmal angezeigt.
3. Secret ins Vault, nie in Chat/Repo:
   `ansible-vault edit inventory/group_vars/all/vault.yml` -> `vault_tailscale_authkey: "tskey-client-..."`

## Neue Maschine ins Tailnet
`scripts/neue-maschine.py` -> Faehigkeit `tailscale` waehlen -> Tags waehlen.
Ergebnis in `host_vars/<name>.yml`:
```yaml
tailscale_tags: ["tag:gmod"]
# nur Subnet-Router:
tailscale_advertise_routes: ["{{ home_network }}"]
```
Dann: Semaphore "Homelab ausrollen", Limit `<name>`, Tags `tailscale` (erst Testlauf).

## Was die Rolle macht
- LXC ohne `/dev/net/tun`: reicht es per `pvesh` (dev-Eintrag) durch und startet den Container einmal neu.
- Paketquelle + Paket, `tailscaled` aktiv, bei Subnet-Router IP-Forwarding.
- Nicht angemeldet -> `tailscale up` mit Tags. Angemeldet -> nur Abweichungen per `tailscale set`.
- Tags kann `tailscale set` nicht aendern: dafuer Hinweis, Aenderung in der Admin-Konsole.
- Firewall: UDP 41641 fuer direkte Verbindungen (sonst laeuft alles ueber Relays, langsamer).

## Pruefen
```bash
tailscale status          # auf dem Host
tailscale ping <name>     # direkte Verbindung? ("via DERP" = Relay)
```
