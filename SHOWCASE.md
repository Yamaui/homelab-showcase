# Homelab (bereinigte Fassung)

Automatisch erzeugt aus meinem privaten Repo (Gitea, CI bei jedem Push).
Interne Adressen, Domains, Namen, Inventar und Geheimnisse sind entfernt bzw. ersetzt.

- Proxmox-Cluster, alles per Ansible + Semaphore, CI mit Gitea Actions (ansible-lint)
- Monitoring: Prometheus, Grafana, Blackbox, Proxmox-Exporter, PV-Anlage
- Netz: Tailscale (Tags/Grants), VPS mit Caddy + nftables, AdGuard Home
- Dienste: Vaultwarden, Gitea, Game-Server (Garry's Mod) mit eigenem Web-Panel
- Naechtliche Drift-Pruefung (Check-Modus)
