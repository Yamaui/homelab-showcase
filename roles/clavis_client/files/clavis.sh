# Verwaltet durch Ansible (Rolle clavis_client)
# Meldet Clavis nach jedem Befehl das aktuelle Verzeichnis (OSC 7). Nur bash, nur im Terminal.
# Andere Shells steigen hier aus: Sie wuerden die folgenden Zeilen schon beim Lesen ablehnen.
[ -n "${BASH_VERSION:-}" ] || return 0
if [ -n "${PS1:-}" ] && [ -t 1 ]; then
    __clavis_osc7() {
        local rc=$? LC_ALL=C s=$PWD out='' c h i
        for ((i = 0; i < ${#s}; i++)); do
            c=${s:i:1}
            case $c in
                [a-zA-Z0-9/._~-]) out+=$c ;;
                *) printf -v h '%02X' "'$c"; out+="%${h: -2}" ;;
            esac
        done
        printf '\033]7;file://%s%s\007' "$HOSTNAME" "$out"
        return $rc
    }
    case ";${PROMPT_COMMAND[*]:-};" in
        *__clavis_osc7*) ;;
        *) PROMPT_COMMAND="__clavis_osc7${PROMPT_COMMAND:+;$PROMPT_COMMAND}" ;;
    esac
fi
