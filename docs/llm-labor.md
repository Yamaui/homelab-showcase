# LLM-Labor (pve03, Bosgame M5)

Modelle liegen einmal auf dem Host und werden in alle LXCs eingebunden. Jedes Backend hat
einen eigenen, dauerhaften LXC. Messungen landen als JSON in einer gemeinsamen Ablage.

| | |
|---|---|
| Host | `pve03` · Rolle `llm_labor` · Tag `llm_labor` |
| Container | Gruppe `llm_labor` · Rolle `llm_runtime` · Tag `llm_runtime` |
| Ablage | `/srv/llm/{modelle,ergebnisse,anweisungen}` (ZFS) |
| Projektdokument | „Projekt LLM-Labor (Bosgame M5)" (Claude-Doc) |

## Aufbau

```
pve03: /srv/llm/
├── modelle/<modell>/<format>/<quant>/   → in jedem LXC /modelle      (nur lesen)
├── ergebnisse/*.json                     → in jedem LXC /ergebnisse   (schreiben)
└── anweisungen/{bausteine,profile}/      → in jedem LXC /anweisungen  (nur lesen)
```

| LXC | Backend | GPU-Geräte | Zweck |
|---|---|---|---|
| `llm-vulkan` | llama.cpp Vulkan | renderD128 | Referenz für Messungen |
| `llm-rocm` | llama.cpp HIP | renderD128, kfd | Vergleich ROCm |
| `llm-dienst` | Gewinner, `llama-server` | renderD128 | Dauerbetrieb (Qwen Code, Texte) |
| später `llm-vllm`, `llm-fork` | | | |

Mounts (`mp0`–`mp2`) und Geräte (`dev0`, `dev1`) trägt die Rolle `llm_labor` ein und überschreibt
sie bei Abweichungen. Diese Nummern in den Labor-LXCs nicht für anderes verwenden.

## Ersteinrichtung (wenn der M5 da ist)

1. **Hardware-Test** (Widerrufsfrist 14 Tage): BIOS auf Performance, kleinen UMA-Wert (z. B. 512 MB),
   feste Lüfterdrehzahl; 24 h Dauerlast, Temperatur beobachten.
2. **Proxmox 9.x installieren**, Node `pve03` dem Cluster `homelab` hinzufügen.
   `zfs list` → Eltern-Dataset in `host_vars/pve03.yml` (`llm_labor_zfs_parent`) eintragen.
3. **Inventar ergänzen**: `beispiele/hosts-ergaenzung.yml`, `beispiele/host_vars/*` (IDs, IPs, `llm_runtime_build_ref`).
   Für pve03 eine Node-Gruppe wie bei den anderen Nodes anlegen (beim 9900K vorgesehene Gruppe für pve03 übernehmen bzw. umbenennen, z. B. `node3_m5`) und prüfen,
   ob `neue-maschine.py` den neuen Node zur Auswahl anbietet.
4. **Playbook ergänzen**: `beispiele/site-ergaenzung.yml` in `playbooks/site.yml`.
5. **Host ausrollen**: „Homelab ausrollen", Limit `pve03`, Tags `base,llm_labor`.
   Danach **pve03 neu starten** (GTT-Grenze wirkt erst dann). Prüfen:
   ```bash
   cat /sys/module/ttm/parameters/pages_limit     # 27648000
   ```
6. **LXCs anlegen** wie gewohnt (Debian 13, unprivilegiert, z. B. 4 Kerne, 8 GB RAM, 30 GB Platte),
   `neue-maschine.py`, Bootstrap.
7. **Noch einmal den Host ausrollen** (Tags `llm_labor`): jetzt werden Mounts und Geräte eingetragen,
   laufende LXCs starten dabei neu.
8. **Container ausrollen**: Limit `llm_labor`, Tags `llm_runtime`. Der erste Build dauert 5–20 Minuten.
9. **Erstes Modell laden** (auf pve03) und messen (in `llm-vulkan`), siehe unten.

## ROCm (offen, beim Aufbau festlegen)

AMD liefert ROCm-Pakete offiziell nur für Ubuntu und RHEL. Die Rolle installiert ROCm deshalb aus
einem fertigen Archiv für `gfx1151` (`llm_runtime_rocm_tarball_url`), z. B. aus AMDs TheRock-Builds.
Beim Aufbau die aktuelle Quelle prüfen und die URL in `host_vars/llm-rocm.yml` eintragen.

Den GPU-Treiber (amdgpu) liefert der Kernel des Hosts. Nach jedem Kernel-Update von pve03
zuerst `llm-rocm` testen.

## Alltag

### Modell laden (auf pve03)
```bash
modell-laden unsloth/Qwen4-35B-A3B-GGUF qwen4-35b-a3b gguf UD-Q6_K_XL
```
- Erneut aufrufen = nur geänderte Dateien werden nachgeladen (z. B. nach einem Re-Upload).
- Stand (Commit) steht in `/srv/llm/modelle/<modell>/QUELLE.md` und `<quant>/.commit`.
- Je Modell höchstens 2–3 Quantisierungen behalten. Löschen: `<quant>/` und `.hf/<quant>/` entfernen
  (Details in `/srv/llm/modelle/LIESMICH.md`).

### Messen (in einem Labor-LXC)
```bash
labor-messen qwen4-35b-a3b/gguf/UD-Q6_K_XL --notiz "Baseline"
```
Bricht ab, wenn `llm-dienst` läuft (belegt sonst GPU-Speicher). Auf pve03 vorher `pct stop <ID>`.

### Vergleichen (in jedem LXC oder auf pve03 mit Pfad)
```bash
labor-auswertung                    # alle Messungen
labor-auswertung --letzte --modell qwen4
labor-auswertung --csv > vergleich.csv
```

### Mit Anweisungsprofil arbeiten
```bash
ki-lauf --liste
ki-lauf --profil bewerbung entwurf.md
ki-lauf --profil coding --kontextdatei QWEN.md    # für Qwen Code
```
Bausteine und Profile liegen im Repo unter `files/llm-anweisungen/`, siehe dortige README.

### llama.cpp aktualisieren
1. Snapshot: `pct snapshot <ID> vor-update-$(date +%F)` (auf pve03).
2. `llm_runtime_build_ref` in `host_vars/<lxc>.yml` auf den neuen Tag setzen, committen, pushen.
3. „Homelab ausrollen", Limit `<lxc>`, Tags `llm_runtime`.
4. Neuer Build liegt in `/opt/llama.cpp/builds/<commit>-<backend>/`, `aktuell` zeigt darauf.
   Die letzten 3 Builds bleiben erhalten.

**Alt gegen neu vergleichen:** vor dem Update messen, danach messen. Der Build-Commit steht in jeder
JSON, `labor-auswertung` zeigt beide Zeilen nebeneinander.

**Zurück zum alten Stand:** `llm_runtime_build_ref` wieder auf den alten Tag setzen und ausrollen. Der Build
existiert noch, es wird nichts neu gebaut, nur `aktuell` umgestellt.

## Datensicherung

Gesichert wird auf pve02 (nur auf die HDDs). Die Labor-Ordner sind Bind-Mounts – die
Proxmox-Sicherung (vzdump) der LXCs **nimmt sie nicht mit**. Deshalb getrennt regeln:

| Ordner | Sichern? | Wie |
|---|---|---|
| `/srv/llm/modelle` | nein | jederzeit neu ladbar, `QUELLE.md` nennt Repo und Commit |
| `/srv/llm/ergebnisse` | **ja** | restic (Rolle `backup_client`) auf pve03 selbst, Ziel HDD auf pve02 |
| `/srv/llm/anweisungen` | nein | Quelle ist das Git-Repo |
| LXCs selbst | ja | normale Proxmox-Sicherung, Ziel HDD auf pve02 |

## Regeln für vergleichbare Messungen

1. Immer nur ein Container misst; `llm-dienst` ist gestoppt.
2. Performance-Modus und feste Lüfterdrehzahl, keine Backups/Updates während der Messung.
3. Vulkan und ROCm auf demselben `llm_runtime_build_ref`.
4. Ergebnisse nie überschreiben oder löschen (eine Datei je Messung).

## Fehlersuche

| Problem | Prüfen |
|---|---|
| `llama-bench` findet keine GPU | im LXC `ls -l /dev/dri /dev/kfd`; Vulkan: `vulkaninfo --summary` |
| Modell lädt nicht (Speicher) | GTT-Grenze: `cat /sys/module/ttm/parameters/pages_limit`; läuft `llm-dienst`? |
| `/ergebnisse` nicht schreibbar | auf pve03: `ls -ln /srv/llm` – Besitzer muss 100000 sein |
| LXC ohne Mounts | Host-Rolle erneut ausrollen; CT-ID in `host_vars` (`proxmox_vmid`) prüfen |
