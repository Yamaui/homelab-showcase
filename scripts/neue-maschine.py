#!/usr/bin/env python3
"""Neue Maschine (LXC/VM) ins Ansible-Inventar aufnehmen.

Fragt alles Noetige ab, traegt die Maschine in inventory/hosts.yml ein
(Kommentare bleiben erhalten), legt host_vars/<name>.yml an, prueft das
Ergebnis, holt den SSH-Host-Key und committet die Aenderung.

Aufruf (aus beliebigem Ordner):  ~/homelab-ansible/scripts/neue-maschine.py
Benoetigt: sudo apt install python3-ruamel.yaml
"""
import ipaddress
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from ruamel.yaml import YAML
    from ruamel.yaml.comments import CommentedMap
except ImportError:
    sys.exit("Fehlt: ruamel.yaml  ->  sudo apt install python3-ruamel.yaml")

REPO = Path(__file__).resolve().parent.parent
HOSTS = REPO / "inventory" / "hosts.yml"
HOST_VARS = REPO / "inventory" / "host_vars"
NETWORK = ipaddress.ip_network("192.168.1.0/24")

# Standort-Gruppen mit ihrem IP-Bereich (letzte Stelle)
STANDORTE = {
    "infra":        ("Infrastruktur (node-unabhaengig)", 160, 169),
    "node1_nuc":    ("Node 1: NUC (pve01)",               170, 189),
    "node2_13900k": ("Node 2: 13900K (pve02)",            190, 209),
    "node3_9900k":  ("Node 3: 9900K (pve03)",             210, 229),
}
NICHT_WAEHLBAR = {"proxmox_nodes", "ungrouped"}

# Tailscale-Tags (muessen in der Tailnet-Policy unter tagOwners stehen)
TAILSCALE_TAGS = [
    ("tag:vps",    "tag:vps     VPS (Caddy + Portweiterleitung)"),
    ("tag:gmod",   "tag:gmod    Spieleserver (UDP 27015 vom VPS)"),
    ("tag:web",    "tag:web     Web-Dienst hinter Caddy (80/443 vom VPS)"),
    ("tag:dns", "tag:dns     DNS-Filter (AdGuard) fuers Tailnet"),
    ("tag:monitoring", "tag:monitoring Prometheus (node_exporter im Tailnet)"),
    ("tag:router", "tag:router  Subnet-Router fuers Heimnetz"),
]

yaml = YAML()
yaml.preserve_quotes = True
yaml.indent(mapping=2, sequence=4, offset=2)
yaml.width = 200


# ------------------------------------------------------------------ Eingabe
def frage(text, standard=None, pruefen=None):
    hinweis = f" [{standard}]" if standard not in (None, "") else ""
    while True:
        antwort = input(f"{text}{hinweis}: ").strip()
        if not antwort and standard is not None:
            antwort = str(standard)
        fehler = pruefen(antwort) if pruefen else None
        if fehler:
            print(f"  ! {fehler}")
            continue
        return antwort


def ja_nein(text, standard=True):
    zeichen = "J/n" if standard else "j/N"
    antwort = input(f"{text} [{zeichen}]: ").strip().lower()
    if not antwort:
        return standard
    return antwort in ("j", "ja", "y", "yes")


def auswahl(text, optionen, mehrfach=False):
    """optionen: Liste von (schluessel, beschreibung)."""
    print(f"\n{text}")
    for i, (_, beschreibung) in enumerate(optionen, 1):
        print(f"  {i:2}) {beschreibung}")
    while True:
        if mehrfach:
            roh = input("Nummern mit Leerzeichen/Komma (leer = keine): ").strip()
            if not roh:
                return []
            teile = re.findall(r"\d+", roh)
        else:
            roh = input("Nummer: ").strip()
            teile = re.findall(r"\d+", roh)[:1]
        try:
            nummern = sorted({int(t) for t in teile})
            if all(1 <= n <= len(optionen) for n in nummern) and nummern:
                gewaehlt = [optionen[n - 1][0] for n in nummern]
                return gewaehlt if mehrfach else gewaehlt[0]
        except ValueError:
            pass
        print(f"  ! Ungueltige Eingabe (erkannt: {teile or 'nichts'}, erlaubt: 1-{len(optionen)})")


# ------------------------------------------------------------------ Inventar
def alle_hosts(inv):
    """{hostname: ansible_host} ueber alle Gruppen."""
    ergebnis = {}
    for gruppe in inv["all"]["children"].values():
        for name, werte in ((gruppe or {}).get("hosts") or {}).items():
            ip = (werte or {}).get("ansible_host") if werte else None
            if ip or name not in ergebnis:
                ergebnis[name] = ip
    return ergebnis


def naechste_freie_ip(belegt, von, bis):
    for letzte in range(von, bis + 1):
        ip = str(NETWORK.network_address + letzte)
        if ip not in belegt:
            return ip
    return None


def gruppe_hosts(inv, gruppe):
    """Liefert die hosts-Map einer Gruppe als Block-Mapping (legt sie bei Bedarf an)."""
    g = inv["all"]["children"][gruppe]
    if g is None:
        g = CommentedMap()
        inv["all"]["children"][gruppe] = g
    hosts = g.get("hosts")
    if not isinstance(hosts, CommentedMap):
        hosts = CommentedMap()
        g["hosts"] = hosts
    hosts.fa.set_block_style()
    return hosts


def gruppen_kommentar(inv, gruppe):
    """Kommentar hinter dem Gruppennamen, z. B. '# steamcmd'."""
    try:
        token = inv["all"]["children"].ca.items[gruppe][2]
        return token.value.strip().lstrip("#").strip() if token else ""
    except (KeyError, IndexError, AttributeError):
        return ""


# ------------------------------------------------------------------ Hilfen
def befehl(cmd, **kw):
    return subprocess.run(cmd, cwd=REPO, text=True, capture_output=True, **kw)


def main():
    inv = yaml.load(HOSTS)
    kinder = inv["all"]["children"]
    vorhandene = alle_hosts(inv)
    belegte_ips = {ip for ip in vorhandene.values() if ip}

    print("=" * 60)
    print(" Neue Maschine ins Homelab-Inventar aufnehmen")
    print("=" * 60)

    # 1. Typ
    typ = auswahl("Was fuer eine Maschine?", [("lxc", "LXC-Container"), ("vm", "VM (aus Cloud-Init-Vorlage)")])

    # 2. Name
    def name_ok(n):
        if not re.fullmatch(r"[a-z][a-z0-9-]{1,30}", n):
            return "Nur Kleinbuchstaben, Ziffern und '-', mit Buchstabe beginnen"
        if n in vorhandene or n in kinder:
            return f"'{n}' gibt es schon im Inventar"
        return None
    name = frage("\nName der Maschine (z. B. adguard)", pruefen=name_ok)

    # 3. Standort
    standort = auswahl("Auf welchem Node / in welchem Bereich?",
                       [(k, f"{v[0]}  (.{v[1]}-.{v[2]})") for k, v in STANDORTE.items() if k in kinder])
    _, von, bis = STANDORTE[standort]

    # 4. IP und ID
    vorschlag = naechste_freie_ip(belegte_ips, von, bis)

    def ip_ok(eingabe):
        try:
            ip = ipaddress.ip_address(eingabe if "." in eingabe else str(NETWORK.network_address + int(eingabe)))
        except ValueError:
            return "Keine gueltige IP (oder letzte Stelle, z. B. 172)"
        if ip not in NETWORK:
            return f"IP muss in {NETWORK} liegen"
        if str(ip) in belegte_ips:
            return "IP ist im Inventar schon vergeben"
        letzte = int(str(ip).split(".")[-1])
        if not von <= letzte <= bis:
            print(f"  ! Hinweis: .{letzte} liegt ausserhalb des Bereichs .{von}-.{bis}")
        return None
    ip_eingabe = frage("IP-Adresse (oder nur letzte Stelle)", vorschlag, ip_ok)
    ip = ip_eingabe if "." in ip_eingabe else str(NETWORK.network_address + int(ip_eingabe))
    letzte_stelle = int(ip.split(".")[-1])
    vmid = int(frage("Proxmox-ID", letzte_stelle, lambda v: None if v.isdigit() and int(v) >= 100 else "Zahl >= 100"))

    # 5. Faehigkeiten
    faehigkeiten_optionen = [
        (g, f"{g:<15} {gruppen_kommentar(inv, g)}")
        for g in kinder if g not in STANDORTE and g not in NICHT_WAEHLBAR
    ]
    faehigkeiten = auswahl("Welche Faehigkeiten soll die Maschine bekommen?", faehigkeiten_optionen, mehrfach=True)

    # 5b. Tailscale
    ts_tags = []
    if "tailscale" in faehigkeiten:
        while not ts_tags:
            ts_tags = auswahl("Welche Tailscale-Tags? (mind. einer)", TAILSCALE_TAGS, mehrfach=True)

    # 5c. Groesse (nur VMs, fuer playbooks/vm-anlegen.yml)
    vm_groesse = {}
    if typ == "vm":
        zahl = lambda v: None if v.isdigit() and int(v) > 0 else "Ganze Zahl > 0"
        print("\nGroesse der VM:")
        vm_groesse["vm_cores"] = int(frage("  CPU-Kerne", 2, zahl))
        vm_groesse["vm_memory_gb"] = int(frage("  RAM in GB", 2, zahl))
        vm_groesse["vm_disk_gb"] = int(frage("  Festplatte in GB", 20, zahl))

    # 6. Zusaetzliche Ports
    ports = []
    print("\nZusaetzliche Firewall-Freigaben (SSH, Ping, node_exporter und")
    print("Ports aus den Faehigkeiten sind automatisch dabei).")
    while ja_nein("Weitere Port-Freigabe hinzufuegen?", standard=False):
        port = int(frage("  Port", pruefen=lambda p: None if p.isdigit() and 0 < int(p) < 65536 else "1-65535"))
        proto = frage("  Protokoll (tcp/udp)", "tcp", lambda p: None if p in ("tcp", "udp") else "tcp oder udp")
        quelle = frage("  Von wo? (heimnetz / any / IP/Netz)", "heimnetz")
        quelle = "192.168.1.0/24" if quelle == "heimnetz" else quelle
        kommentar = frage("  Beschreibung", f"Port {port}")
        ports.append({"port": port, "proto": proto, "source": quelle, "comment": kommentar})

    # ------------------------------------------------------------ Zusammenfassung
    print("\n" + "=" * 60)
    print(f" Typ:          {typ.upper()}")
    print(f" Name:         {name}")
    print(f" IP / ID:      {ip} / {vmid}")
    print(f" Standort:     {standort}")
    print(f" Faehigkeiten: {', '.join(faehigkeiten) or '-'}")
    if vm_groesse:
        print(f" Groesse:      {vm_groesse['vm_cores']} Kerne, {vm_groesse['vm_memory_gb']} GB RAM, {vm_groesse['vm_disk_gb']} GB")
    if ts_tags:
        print(f" Tailscale:    {', '.join(ts_tags)}" + ("  + Subnet-Router" if "tag:router" in ts_tags else ""))
    for p in ports:
        print(f" Port:         {p['port']}/{p['proto']} von {p['source']} ({p['comment']})")
    print("=" * 60)
    if not ja_nein("So eintragen?"):
        sys.exit("Abgebrochen - nichts geaendert.")

    # ------------------------------------------------------------ Schreiben
    eintrag = CommentedMap()
    eintrag["ansible_host"] = ip
    gruppe_hosts(inv, standort)[name] = eintrag
    for g in faehigkeiten:
        gruppe_hosts(inv, g)[name] = None
    yaml.dump(inv, HOSTS)

    hv = HOST_VARS / f"{name}.yml"
    zeilen = ["---", f"proxmox_vmid: {vmid}"]
    if ports:
        zeilen += ["", "# Zusaetzliche Freigaben nur fuer diese Maschine", "firewall_allow:"]
        for p in ports:
            zeilen.append(f'  - {{ port: {p["port"]}, proto: {p["proto"]}, '
                          f'source: "{p["source"]}", comment: "{p["comment"]}" }}')
    if vm_groesse:
        zeilen += ["", "# Groesse (playbooks/vm-anlegen.yml)"] + [f"{k}: {v}" for k, v in vm_groesse.items()]
    if ts_tags:
        zeilen += ["", "# Tailscale", f"tailscale_tags: [{', '.join(chr(34) + t + chr(34) for t in ts_tags)}]"]
        if "tag:router" in ts_tags:
            zeilen.append('tailscale_advertise_routes: ["{{ home_network }}"]')
    hv.write_text("\n".join(zeilen) + "\n")
    print(f"\n✔ {HOSTS.relative_to(REPO)} aktualisiert")
    print(f"✔ {hv.relative_to(REPO)} angelegt")

    # ------------------------------------------------------------ Pruefen
    pruefung = befehl(["ansible-inventory", "--host", name])
    if pruefung.returncode != 0 or ip not in pruefung.stdout:
        print("\n✘ Pruefung fehlgeschlagen - Aenderungen werden zurueckgenommen:")
        print(pruefung.stderr or pruefung.stdout)
        befehl(["git", "checkout", "--", str(HOSTS)])
        hv.unlink(missing_ok=True)
        sys.exit(1)
    liste = json.loads(befehl(["ansible-inventory", "--list"]).stdout)
    gruppen = [g for g, d in liste.items() if isinstance(d, dict) and name in d.get("hosts", [])]
    print(f"✔ Inventar gueltig - {name} ist in: {', '.join(gruppen)}")

    # ------------------------------------------------------------ Host-Key
    known_hosts = Path.home() / ".ssh" / "known_hosts"
    scan = befehl(["ssh-keyscan", "-T", "5", "-t", "ed25519", ip]) if shutil.which("ssh-keyscan") else None
    if scan and scan.returncode == 0 and scan.stdout.strip():
        befehl(["ssh-keygen", "-R", ip])  # alten Eintrag (gleiche IP) entfernen
        with known_hosts.open("a") as f:
            f.write(scan.stdout)
        print("✔ SSH-Host-Key gespeichert")
    else:
        if typ == "vm":
            print("- VM gibt es noch nicht - Host-Key holt 'Neue VM anlegen' automatisch")
        else:
            print("! Maschine nicht erreichbar - Host-Key spaeter holen mit:")
            print(f"    ssh-keyscan -t ed25519 {ip} >> ~/.ssh/known_hosts")

    # ------------------------------------------------------------ Git
    befehl(["git", "add", str(HOSTS), str(hv)])
    commit = befehl(["git", "commit", "-m", f"{name} hinzugefuegt ({typ.upper()}, {ip})"])
    print("✔ Git-Commit erstellt" if commit.returncode == 0 else f"! Git: {commit.stdout or commit.stderr}")

    # ------------------------------------------------------------ Naechste Schritte
    print("\nNaechste Schritte in Semaphore:")
    schritt = 1
    if typ == "vm":
        print(f"  {schritt}. 'Neue VM anlegen'            Limit: {name}  Testlauf: aus")
        schritt += 1
    if typ == "lxc":
        print(f"  {schritt}. 'Neue Maschine (Bootstrap)'  Limit: {name}  Testlauf: aus")
        schritt += 1
    print(f"  {schritt}. 'Homelab ausrollen'          Limit: {name}  Testlauf: an")
    print(f"  {schritt + 1}. 'Homelab ausrollen'          Limit: {name}  Testlauf: aus")
    if "docker_hosts" in faehigkeiten and typ == "lxc":
        print(f"\n  Docker im LXC: vorher auf dem Node  pct set {vmid} --features nesting=1,keyctl=1")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nAbgebrochen.")
