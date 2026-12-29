#!/bin/sh
# Puts what `moult hook` prints into the form of Agent Plugins 1.1.0: context at
# the start and at a prompt, and a denial before a tool call. The format has no
# "ask" and no text beside a call, so a reminder there is dropped.
# Standard input goes on to Moult.

which=$1
if ! command -v moult >/dev/null 2>&1; then
    if [ "$which" = start ]; then
        printf '%s\n' '{"additional_context":"Install Moult from https://github.com/papaonlegs/moult and put it on PATH."}'
    fi
    exit 0
fi

said=$(moult hook "$which") || exit 1
[ -n "$said" ] || exit 0
export LC_ALL=C

if [ "$which" = tool ]; then
    # Moult writes JSON with every quote in a text escaped, so these names can
    # only be found where they are names.
    case $said in
        *'"permissionDecision":"deny"'* | *'"permissionDecision":"ask"'*) ;;
        *) exit 0 ;;
    esac
    # The reason is a JSON string already, and is taken as it is.
    reason=$(printf '%s\n' "$said" | sed -n -E 's/.*"permissionDecisionReason":"(([^"\\]|\\.)*)".*/\1/p')
    [ -n "$reason" ] || reason='Moult: the user guards this step, and it has not run. Ask the user.'
    printf '{"decision":"deny","reason":"%s"}\n' "$reason"
    exit 0
fi

# Plain text becomes a JSON string. Other control characters are left out.
tab=$(printf '\t')
text=$(printf '%s\n' "$said" |
    tr -d '\000-\010\013-\037' |
    sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' -e "s/$tab/\\\\t/g" |
    awk 'NR > 1 { printf "%s", "\\n" } { printf "%s", $0 }')
printf '{"additional_context":"%s\\n"}\n' "$text"
