# VPS (IONOS, Debian 13) - Eingang aus dem Internet

```
Internet -> IONOS-Firewall -> VPS: UFW
   443/80 tcp  -> Caddy (nach Hostname)  -> Tailnet -> Web-VMs (tag:web)
   27015 udp   -> nftables (edge_nat)     -> Tailnet -> ttt (tag:gmod)
Verwaltung: nur ueber Tailscale (Controller = tag:controller, du = Admin)
```

| | |
|---|---|
| Einstellungen | `inventory/host_vars/vps.yml` (`edge_sites`, `edge_forwards`) |
| Caddy | `/etc/caddy/Caddyfile`, `journalctl -u caddy` |
| Weiterleitung | `/etc/nftables.d/edge-nat.nft`, `systemctl status edge-nat`, `nft list table ip edge_nat` |
| IONOS-Firewall | 80/tcp, 443/tcp, 27015/udp, 41641/udp - **kein 22** |

## Neue Web-Seite
1. Dienst-VM mit `tag:web` (bzw. passendem Tag) ins Tailnet bringen.
2. A-Record `<name>.example.org` -> VPS-IP bei IONOS.
3. In `edge_sites` den Eintrag auf `enabled: true` setzen -> "Homelab ausrollen", Limit `vps`.

## Neues Spiel / UDP-Port
1. `edge_forwards` ergaenzen, Port in der IONOS-Firewall freigeben.
2. Tailscale-ACL: `tag:vps` -> Ziel-Tag:Port erlauben.
