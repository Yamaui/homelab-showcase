# AdGuard Home

LXC `adguard` (ID 175, 192.168.1.175, pve01), Gruppe `dns`, Rolle `adguard`, Tailscale `tag:dns`.
Oberflaeche: http://192.168.1.175 bzw. http://adguard.home (Benutzer `admin`, `vault_adguard_password`).

## Was Ansible verwaltet (ueber die API, Skript /root/adguard-abgleich.py)
- Ersteinrichtung (Assistent), danach nur noch Abgleich
- Upstreams: Quad9 + Cloudflare per DoH, DNSSEC an, PTR fuer lokale IPs ueber die FritzBox
- Filterlisten: HaGeZi Pro, OISD Big, EasyList Germany (fehlende werden ergaenzt)
- Lokale Namen `<host>.home` fuer alle Maschinen im Heimnetz (aus dem Inventar); nur `.home`-Eintraege
  werden verwaltet. Weitere: `adguard_extra_names` (z. B. `fritz: 192.168.1.1`).
Alles andere (Clients, eigene Regeln, weitere Listen, Updates) gehoert der Oberflaeche und bleibt.

## FritzBox
- Heimnetz -> Netzwerk -> Netzwerkeinstellungen -> IPv4: Lokaler DNS-Server 192.168.1.175
- IPv6: "Unique Local Addresses (ULA) immer zuweisen" + DNSv6-Server = ULA-Adresse von adguard (`ip -6 addr`);
  sonst fragen Geraete ueber IPv6 an AdGuard vorbei.

## Tailnet
Tailscale-Admin -> DNS -> Nameserver: Tailnet-IP von adguard, "Override DNS servers" an.
Grant: Mitglieder + tag:vps -> tag:dns udp/tcp 53 (sonst verliert der VPS seine Namensaufloesung).
