#!/usr/bin/env bash
# neue-vm.sh - Debian-13-VM aus dem Cloud-Image auf diesem Proxmox-Node anlegen.
#
# Liegt zusammen mit diesen Dateien in einem Ordner (z. B. /root/vm-vorlage):
#   controller.pub         oeffentlicher SSH-Key des Ansible-Controllers (Pflicht)
#   debian-13.qcow2        Vorlage; wird beim ersten Lauf automatisch geladen
#
# Aufruf:  ./neue-vm.sh             VM anlegen
#          ./neue-vm.sh --update    Vorlage (Cloud-Image) neu herunterladen
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
KEY="$DIR/controller.pub"
IMAGE="$DIR/debian-13.qcow2"
IMAGE_URL="https://cloud.debian.org/images/cloud/trixie/latest/debian-13-genericcloud-amd64.qcow2"

NETZ="192.168.1"
GATEWAY="$NETZ.1"
BRIDGE="vmbr0"
CIUSER="admin"

rot()  { printf '\033[31m%s\033[0m\n' "$*"; }
gruen(){ printf '\033[32m%s\033[0m\n' "$*"; }
fett() { printf '\033[1m%s\033[0m\n' "$*"; }
abbruch() { rot "Fehler: $*"; exit 1; }

# frage "Text" "Standard" -> Antwort in $ANTWORT
frage() {
    local text="$1" standard="${2:-}"
    if [[ -n "$standard" ]]; then
        read -r -p "$text [$standard]: " ANTWORT
        ANTWORT="${ANTWORT:-$standard}"
    else
        read -r -p "$text: " ANTWORT
    fi
}

ja() {  # ja "Frage" "j|n"
    local standard="${2:-n}"
    frage "$1 (j/n)" "$standard"
    [[ "$ANTWORT" =~ ^[jJyY] ]]
}

zahl() {  # zahl "Text" "Standard" min max -> $ANTWORT
    while true; do
        frage "$1" "$2"
        if [[ "$ANTWORT" =~ ^[0-9]+$ ]] && (( ANTWORT >= $3 && ANTWORT <= $4 )); then
            return
        fi
        rot "  Bitte eine Zahl zwischen $3 und $4."
    done
}

# ------------------------------------------------------------ Voraussetzungen
[[ $EUID -eq 0 ]] || abbruch "bitte als root auf dem Proxmox-Node ausfuehren."
command -v qm >/dev/null || abbruch "qm nicht gefunden - ist das ein Proxmox-Node?"

if [[ "${1:-}" == "--update" ]]; then
    rm -f "$IMAGE"
fi

[[ -s "$KEY" ]] || abbruch "$KEY fehlt.
  Auf dem Controller:  cat ~/.ssh/id_ed25519.pub
  Die Zeile hier speichern:  nano $KEY"
grep -qE '^(ssh-ed25519|ssh-rsa|ecdsa-sha2-)' "$KEY" \
    || abbruch "$KEY sieht nicht nach einem oeffentlichen SSH-Key aus."
grep -q "PRIVATE KEY" "$KEY" && abbruch "$KEY enthaelt einen PRIVATEN Key - nur die .pub-Zeile verwenden!"

if [[ ! -s "$IMAGE" ]]; then
    fett "Vorlage fehlt - lade Debian 13 Cloud-Image ..."
    wget -q --show-progress -O "$IMAGE.tmp" "$IMAGE_URL"
    mv "$IMAGE.tmp" "$IMAGE"
fi

# Speicher, die VM-Platten aufnehmen koennen: Name, Typ, frei (GiB)
mapfile -t SPEICHER < <(pvesm status --content images 2>/dev/null \
    | awk 'NR>1 && $3=="active" {printf "%s %s %d\n", $1, $2, $6/1048576}')
(( ${#SPEICHER[@]} > 0 )) || abbruch "kein Speicher fuer VM-Platten gefunden."

speicher_waehlen() {  # speicher_waehlen "Text" -> $WAHL (Name), $WAHL_FREI (GiB)
    echo "$1"
    local i=1 s
    for s in "${SPEICHER[@]}"; do
        read -r name typ frei <<<"$s"
        printf "  %d) %-12s %-8s %6d GiB frei\n" "$i" "$name" "$typ" "$frei"
        ((i++))
    done
    zahl "  Auswahl" "1" 1 "${#SPEICHER[@]}"
    read -r WAHL _ WAHL_FREI <<<"${SPEICHER[$((ANTWORT-1))]}"
}

groesse_pruefen() {  # groesse_pruefen GB frei -> warnt ab 85 % Fuellstand
    if (( $1 > $2 * 85 / 100 )); then
        rot "  Achtung: $1 GB von $2 GiB frei - ueber 85 % wird ZFS langsam."
        ja "  Trotzdem verwenden?" n || return 1
    fi
}

# ------------------------------------------------------------ Abfragen
echo
fett "Neue VM auf $(hostname)"
echo

while true; do
    frage "Name der VM (klein, z. B. immich)"
    [[ "$ANTWORT" =~ ^[a-z][a-z0-9-]{0,62}$ ]] && break
    rot "  Nur Kleinbuchstaben, Ziffern und '-', mit einem Buchstaben beginnen."
done
NAME="$ANTWORT"

while true; do
    zahl "IP-Adresse: $NETZ." "" 2 254
    IP_ENDE="$ANTWORT"
    if ping -c1 -W1 "$NETZ.$IP_ENDE" >/dev/null 2>&1; then
        rot "  $NETZ.$IP_ENDE antwortet bereits auf Ping - schon vergeben?"
        ja "  Trotzdem verwenden?" n || continue
    fi
    break
done
IP="$NETZ.$IP_ENDE"

while true; do
    zahl "VM-ID" "$IP_ENDE" 100 999999
    if pvesh get /cluster/nextid --vmid "$ANTWORT" >/dev/null 2>&1; then
        break
    fi
    rot "  VM-ID $ANTWORT ist im Cluster schon vergeben."
done
VMID="$ANTWORT"

zahl "CPU-Kerne" "2" 1 "$(nproc)"
KERNE="$ANTWORT"

zahl "RAM in GB" "4" 1 512
RAM_GB="$ANTWORT"

while true; do
    zahl "Systemplatte in GB" "32" 4 4096
    SYS_GB="$ANTWORT"
    speicher_waehlen "Speicher fuer die Systemplatte:"
    groesse_pruefen "$SYS_GB" "$WAHL_FREI" && break
done
SYS_SPEICHER="$WAHL"

ZUSATZ=()  # Eintraege "speicher:groesse"
while ja "Weitere Festplatte hinzufuegen?" n; do
    zahl "  Groesse in GB" "100" 1 65536
    groesse="$ANTWORT"
    speicher_waehlen "  Speicher fuer diese Platte:"
    groesse_pruefen "$groesse" "$WAHL_FREI" || continue
    ZUSATZ+=("$WAHL:$groesse")
done

ja "VM nach dem Anlegen starten?" j && STARTEN=1 || STARTEN=0

# ------------------------------------------------------------ Zusammenfassung
echo
fett "Zusammenfassung"
printf "  %-14s %s\n" "Name:" "$NAME" "VM-ID:" "$VMID" "IP:" "$IP/24 (Gateway $GATEWAY)" \
    "Kerne:" "$KERNE" "RAM:" "$RAM_GB GB" "System:" "$SYS_GB GB auf $SYS_SPEICHER" \
    "Benutzer:" "$CIUSER (Key: $(awk '{print $1, $NF}' "$KEY"))"
n=1
for z in "${ZUSATZ[@]}"; do
    printf "  %-14s %s\n" "Platte scsi$n:" "${z#*:} GB auf ${z%%:*}"
    ((n++))
done
echo
ja "So anlegen?" j || { echo "Abgebrochen, nichts angelegt."; exit 0; }

# ------------------------------------------------------------ Anlegen
set -x
qm create "$VMID" --name "$NAME" --ostype l26 --cpu host --cores "$KERNE" \
    --memory $((RAM_GB * 1024)) --net0 "virtio,bridge=$BRIDGE" \
    --scsihw virtio-scsi-single --agent enabled=1 --onboot 1

qm set "$VMID" --scsi0 "$SYS_SPEICHER:0,import-from=$IMAGE,discard=on,ssd=1,iothread=1"
qm disk resize "$VMID" scsi0 "${SYS_GB}G"

n=1
for z in "${ZUSATZ[@]}"; do
    qm set "$VMID" "--scsi$n" "${z%%:*}:${z#*:},discard=on,ssd=1,iothread=1"
    ((n++))
done

qm set "$VMID" --ide2 "$SYS_SPEICHER:cloudinit" --boot order=scsi0 \
    --serial0 socket --vga serial0
qm set "$VMID" --ciuser "$CIUSER" --sshkeys "$KEY" \
    --ipconfig0 "ip=$IP/24,gw=$GATEWAY"

(( STARTEN )) && qm start "$VMID"
set +x

echo
gruen "VM $VMID ($NAME) angelegt."
echo "Naechste Schritte auf dem Controller (ca. 1 Minute nach dem Start):"
echo "  ssh $CIUSER@$IP hostname"
echo "  ~/homelab-ansible/scripts/neue-maschine.py"
(( ${#ZUSATZ[@]} > 0 )) && echo "Hinweis: Zusatzplatten sind leer und unformatiert."
exit 0
