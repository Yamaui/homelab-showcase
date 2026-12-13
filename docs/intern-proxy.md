# Interner Reverse-Proxy (`https://<name>.home.example.org`)

Dienste per Name statt IP:Port, mit echtem Let's-Encrypt-Zertifikat (kein Browser-Warnhinweis).

| Teil | Wo |
|---|---|
| Caddy (Wildcard-Zertifikat, Weiterleitung) | LXC `proxy` (CT 162, .162), Rolle `intern_proxy` |
| Namen -> Proxy | AdGuard: Umschreibung `*.home.example.org -> 192.168.1.162` |
| Zertifikat | DNS-Challenge bei IONOS (`vault_ionos_dns_token`) |

Oeffentlich gibt es **keinen** DNS-Eintrag: die Namen funktionieren nur mit AdGuard als DNS
(Heimnetz und Tailnet). Im CT-Log steht nur `*.home.example.org`.

## Namen aendern / hinzufuegen
`intern_sites` in `roles/intern_proxy/defaults/main.yml` (oder ueberschreiben in
`inventory/group_vars/intern_proxy.yml`), dann:

    ansible-playbook playbooks/site.yml --tags proxy

## SSH per Name
Schon vorhanden: AdGuard loest `<host>.home` auf (z. B. `ssh admin@example.org`).
Kurz `ssh panel` geht mit DNS-Suffix `home` (Windows: Netzwerkadapter -> IPv4 -> Erweitert
-> DNS -> Suffix "home"; Linux/mac: `Host *` mit `CanonicalDomains home` + `CanonicalizeHostname yes` in `~/.ssh/config`).

## Fehlersuche
    journalctl -u caddy -n 50 --no-pager | grep -iE "error|acme|ionos"
    curl -sI https://portal.home.example.org
    dig +short portal.home.example.org @192.168.1.175
