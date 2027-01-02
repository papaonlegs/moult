#!/bin/bash
# What a person at a terminal can do and a session's shell can't.
#
#   tests/terminal/run.sh ./moult
#
# It needs bash and `script` (on macOS `expect`), which gives a command a
# terminal of its own.
set -u
# `script` would wait for an input that stays open.
exec </dev/null
moult=$(realpath "${1:?which program?}")
dir=$(mktemp -d) || exit 2
trap 'rm -rf "$dir"' EXIT
export MOULT_DIR=$dir/store MOULT_SESSION=quiet-heron
passed=0; failed=0
check() { # label, command...
    local label=$1; shift
    if "$@" >/dev/null 2>&1; then passed=$((passed + 1)); echo "ok   $label"; else failed=$((failed + 1)); echo "FAIL $label"; fi
}
# The same with `expect`: the `script` of macOS wants a terminal itself.
on_a_mac() { # right|wrong|nothing, command
    HOW=$1 COMMAND=$2 CUT="'$moult' purge '${cut_id:-}' --text copper >'$dir/cut' 2>&1" expect -c '
        log_user 0; set timeout 10; set all ""
        spawn -noecho bash -c $env(COMMAND)
        expect {
            -re {Enter shows the next one: } { append all $expect_out(buffer); send "\r"; exp_continue }
            -re {Type ([0-9]+) to agree:} {
                append all $expect_out(buffer)
                if {[info exists env(MEANWHILE)]} { exec bash -c $env(MEANWHILE) }
                if {$env(HOW) eq "after-cut"} {
                    if {[catch {exec bash -c $env(CUT) </dev/null}]} { send "\r" } else { send "$expect_out(1,string)\r" }
                }
                switch $env(HOW) { right { send "$expect_out(1,string)\r" } wrong { send "0000\r" } nothing { send "\r" } }
                exp_continue
            }
            eof { append all $expect_out(buffer) }
            timeout { exit 99 }
        }
        puts -nonewline $all
        exit [lindex [wait] 3]' >"$dir/out" 2>&1
}
# Runs a command in a terminal and types what `answer` makes of the code shown.
at_terminal() { # right|wrong|nothing|after-cut, command...
    local how=$1; shift
    if [ "$(uname)" = Darwin ]; then on_a_mac "$how" "$*"; return; fi
    local in=$dir/in out=$dir/out; rm -f "$in" "$out"; mkfifo "$in"; : >"$out"
    script -qec "$*" /dev/null <"$in" >"$out" 2>&1 &
    local job=$!
    exec 9>"$in"
    # A long text comes in parts, and Enter asks for the next.
    local parts=0
    for _ in $(seq 400); do
        grep -q "to agree:" "$out" && break; kill -0 $job 2>/dev/null || break
        if [ "$(grep -o "Enter shows the next one:" "$out" | wc -l)" -gt $parts ]; then parts=$((parts + 1)); echo >&9; continue; fi
        sleep 0.05
    done
    local code; code=$(grep -o 'Type [0-9]*' "$out" | tail -1 | cut -d' ' -f2)
    [ -z "${MEANWHILE:-}" ] || bash -c "$MEANWHILE"
    # A command that asked for nothing has ended, and nobody reads what is typed.
    kill -0 $job 2>/dev/null && case $how in
        right) echo "$code" >&9 ;;
        after-cut)
            if "$moult" purge "$cut_id" --text copper </dev/null >"$dir/cut" 2>&1; then
                echo "$code" >&9
            else
                echo >&9
            fi ;;
        wrong) echo "0000" >&9 ;;
        nothing) echo >&9 ;;
    esac
    wait $job; local rc=$?
    exec 9>&-
    return $rc
}
has() { "$moult" get "$1" | grep -qF -- "$2"; }
hasnt() { ! has "$1" "$2"; }
none() { ! "$moult" get "$1"; }

"$moult" init || exit 2
"$moult" rule "Never move the kettle." >/dev/null 2>&1 </dev/null
check "a rule from a shell without a terminal is only reported" has 1 "#1 rule reported "
"$moult" confirm 1 </dev/null >/dev/null 2>&1
check "and can't be confirmed from there" none 2
echo 1234 | "$moult" retire 1 >/dev/null 2>&1
check "or retired, whatever is piped in" hasnt 1 "withdrawn"
at_terminal wrong "$moult" confirm 1
check "at a terminal, a wrong code changes nothing" none 2
at_terminal nothing "$moult" rule Moss
check "nor does an empty line" none 2
at_terminal right "$moult" confirm 1
check "the right code makes it the user's own" has 2 "#2 rule user "
check "with the same text" has 2 "Never move the kettle."
check "in place of what was reported" has 1 "[replaced by #2]"
"$moult" remember --kind rule --replaces 2 "Move it." >/dev/null 2>&1
check "which no session replaces" none 3
at_terminal right "$moult" deny "\"Pushing to main\""
check "a denial is the user's" has 3 "#3 permission user "
check "and says that it is one" has 3 "[denied]"
at_terminal right "$moult" retire 2
check "the user retires a rule" has 2 "[withdrawn]"
at_terminal right "$moult" retire 2
check "control: once" none 4

# The commands themselves, once each, as a session's shell runs them.
says() { local want=$1; shift; "$@" 2>&1 </dev/null | grep -qF -- "$want"; }
"$moult" remember --kind log --also "vehicle, wagon" "The car is in the shed." >/dev/null
check "--also gives other words to find a note by" says "#4 log" "$moult" search wagon
"$moult" remember --kind summary --covers 4 "The shed holds the car." >/dev/null
check "--covers says which logs a summary is of" has 5 "covers=#4"
check "list shows one session's notes" says "#5 summary" "$moult" list --author quiet-heron
check "and nobody else's" bash -c "test -z \"\$('$moult' list --author brisk-heron)\""
check "or one kind" bash -c "test \"\$('$moult' list --kind log | grep -c '^#')\" = 1"
check "search takes the same" bash -c "test \"\$('$moult' search shed --kind summary | grep -c '^#')\" = 1"
check "a search that nothing fits well says so" says "None of these has all 2 words searched for; the best has 1" "$moult" search "shed zeppelin"
check "but not among the notes it prints" bash -c "! '$moult' search 'shed zeppelin' 2>/dev/null | grep -q 'None of these'"
check "and nothing found is said too" says "no note matches" "$moult" search zeppelin
check "the name alone gives the first steps" bash -c "'$moult' | grep -q 'moult help lists all commands'"
check "help names every command that there is" bash -c "for c in \$('$moult' completions bash | sed -n 's/.*-le 1 \]; then words=\"\(.*\)\"/\1/p'); do '$moult' help \$c | grep -q \"^moult\" || exit 1; done"
check "and every option in it is one that the command takes" bash -c "export MOULT_DIR='$dir/none'; '$moult' completions bash | sed -n 's/^ *\([a-z]*\)) words=\"\(.*\)\" ;;/\1 \2/p' | while read -r c rest; do case \$c in setup|completions|selftest) continue ;; esac; for o in \$rest; do case \$o in --help) ;; --*) '$moult' \$c \$o 2>&1 </dev/null | grep -q 'no such option' && exit 1 ;; esac; done; done; true"
check "bash takes its completions" bash -c "eval \"\$('$moult' completions bash)\"; COMP_WORDS=(moult reme); COMP_CWORD=1; _moult; [ \"\${COMPREPLY[*]}\" = remember ]"
check "bash offers both remember and remote" bash -c "eval \"\$('$moult' completions bash)\"; COMP_WORDS=(moult rem); COMP_CWORD=1; _moult; [ \"\${COMPREPLY[*]}\" = 'remote remember' ]"
check "a command that isn't there gets a hint" says "moult remember --kind KIND --replaces ID TEXT" "$moult" edit 1 "New."
check "who names a note to update gets the same hint" says "moult remember --kind KIND --replaces ID TEXT" "$moult" update 1 "New."
check "also with the sign before the number, and with an option" says "moult remember --kind KIND --replaces ID TEXT" "$moult" update "#1" --text "New."
check "upgrade names the command for a newer Moult" says "for a newer Moult: moult update" "$moult" upgrade
check "or the nearest" says "did you mean search?" "$moult" serach
check "--version gives one" bash -c "'$moult' --version | grep -Eq '^moult [0-9]+[.][0-9]+[.][0-9]+$'"
check "an option takes its value after =" says "#4 log" "$moult" search wagon --kind=log
check "a yes needs no word" says "no forgotten note matches" "$moult" search --archived zeppelin
check "a store that isn't there is named" says "there is no store in $dir/none" "$moult" status --dir "$dir/none"
check "and one that is there already" says "a store here already" "$moult" init
check "a note without a kind is told how" says "moult remember --kind fact" "$moult" remember "Moss."
check "--help after a command gives the help" bash -c "'$moult' remember --help 2>/dev/null | grep -q 'moult remember --kind KIND TEXT'"
check "and so does -h" bash -c "'$moult' search -h 2>/dev/null | grep -q 'moult search QUERY'"
check "but not as a text after --" bash -c "'$moult' remember --kind log -- --help | grep -q '^#'"
"$moult" remember --kind status --key pr/mill/7 --source mill.md "Open, waits for the miller." >/dev/null
check "now gives what stands under a key" says "Open, waits for the miller." "$moult" now pr/mill
check "and says how keys begin if nothing does" says "pr" "$moult" now barn
check "checked says that it is still true, by its key" says "is checked" "$moult" checked pr/mill/7
check "or by its number" says "is checked" "$moult" checked "$("$moult" now pr/mill/7 | grep -o '^#[0-9]*')"
check "and shows what it vouched for" says "waits for the miller" "$moult" checked pr/mill/7
check "with a stroke at the end too" says "is checked" "$moult" checked pr/mill/7/
"$moult" remember --kind status --key pr/shed "Without a stroke." >/dev/null; "$moult" remember --kind status --key pr/shed/ "Another one, with a stroke." >/dev/null
check "unless something stands under just that" says "Another one, with a stroke." "$moult" checked pr/shed/
MOULT_SESSION=miller "$moult" remember --kind log "Ground the rye." >/dev/null; log=$("$moult" search rye | grep -o '^#[0-9]*' | head -1)
"$moult" remember --kind status --key flour/sacks "Waits for the flour." >/dev/null
"$moult" checked flour/sacks "$log" >/dev/null 2>&1 </dev/null
check "of several, all are checked or none" says "not checked since" "$moult" now flour/sacks
"$moult" remember --kind status --key gate/state --scope project:barn "The barn gate is shut." >/dev/null
"$moult" remember --kind status --key gate/state --scope project:mill "The mill gate is open." >/dev/null
check "a key of two scopes vouches for neither" bash -c "! '$moult' checked gate/state 2>'$dir/err' && grep -q 'project:barn' '$dir/err' && grep -q 'project:mill' '$dir/err'"
mill=$("$moult" now pr/mill/7 | grep -o '^#[0-9]*' | tr -d '#')
"$moult" remember --kind status --key "$mill" "Pier $mill is closed." >/dev/null
check "a number that is also a key has to say which it is" bash -c "! '$moult' checked $mill 2>/dev/null"
"$moult" remember --kind fact --key well/depth "The well is nine feet deep." >/dev/null
well=$("$moult" now well/depth | grep -o '^#[0-9]*' | tr -d '#')
at_terminal right "$moult" confirm "$well"
well=$("$moult" now well/depth | grep -o '^#[0-9]*' | tr -d '#')
check "control: a session can't vouch for the user's note" bash -c "! '$moult' checked '#$well' </dev/null 2>/dev/null"
at_terminal right "$moult" checked "'#$well'"
# A slow machine may need some seconds.
check "the user can" bash -c "'$moult' get '$well' | grep -q 'checked [0-9]s ago'"
check "and refuses a key that nobody has" bash -c "! '$moult' checked pr/mill/8 2>/dev/null"
check "a refused note says only why" bash -c "! '$moult' rule 'Knock.' --key gate 2>&1 </dev/null | grep -q 'stored as reported'"
check "status names what was written as the user" says "Pushing to main" "$moult" status
start=$(env MOULT_SESSION=new-session "$moult" hook start | wc -c | tr -d ' ')
check "status says how much a new session gets ($start bytes)" says "new session here: about $start bytes at its start" "$moult" status
check "a hook gives the user's words" says "Pushing to main" "$moult" hook start
check "status says who was told" says "quiet-heron: yes" "$moult" status
at_terminal right "$moult" rule "--trigger" "\"git push\"" "\"Ask before a push.\""
check "and who wasn't told the latest" says "quiet-heron: NO" "$moult" status
check "the next prompt tells it" says "Ask before a push." "$moult" hook prompt
check "a rule with a trigger comes before a call that fits" bash -c "echo '{\"tool_name\":\"Bash\",\"tool_input\":{\"command\":\"git push\"}}' | '$moult' hook tool | grep -q 'Ask before a push'"
# Setting a program up, for a home folder of its own.
export HOME=$dir/home; mkdir -p "$HOME/.cursor"; echo '{"mine": 1}' >"$HOME/.cursor/mcp.json"
at_terminal wrong "$moult" setup cursor
check "a wrong code changes no settings" grep -qx '{"mine": 1}' "$HOME/.cursor/mcp.json"
check "but shows what would come" grep -q '^+ .*mcpServers' "$dir/out"
MEANWHILE="echo '{\"mine\": 2}' >'$HOME/.cursor/mcp.json'" at_terminal right "$moult" setup cursor
check "settings that change while it asks are left as they are" grep -qx '{"mine": 2}' "$HOME/.cursor/mcp.json"
at_terminal right "$moult" setup cursor
check "the right code sets it up" "$moult" setup cursor --check
"$moult" export "$dir/page" >/dev/null
check "an export holds every note" grep -rqF "The car is in the shed." "$dir/page"
check "a session can't put a store in place of another" says "needs you at a terminal" "$moult" restore "$dir/page"
printf '# Barn\n\nThe owl is back.\n' >"$dir/barn.md"
check "a file is imported" says "1" "$moult" import --under "$dir" "$dir/barn.md"
printf '# Barn\n\nThe lantern hangs by the ladder now.\n' >"$dir/lamp.md"; "$moult" import --under "$dir" "$dir/lamp.md" >/dev/null
printf '# Barn\n\nThe lantern went to the mill.\n' >"$dir/lamp.md"
check "a changed file is imported again" says "1 new, 0 known, 1 no longer in it" "$moult" import --under "$dir" "$dir/lamp.md"
check "what is gone from it is marked" says "[gone from its file]" "$moult" search ladder
check "and comes after what holds" bash -c "'$moult' search lantern | grep '^#' | tail -1 | grep -qF '[gone from its file]'"
check "and listed by its name" says "owl is back" "$moult" list --from barn.md
printf '{"format":"artificial-persona.memory.v1","notes":[{"id":"n1","topic":"spool","text":"The spool is of birch.","kind":"convention","key":"mill/spool"}]}' >"$dir/other.json"
check "another program's notes are only shown first" says "Nothing of that is stored yet" "$moult" import --under "$dir" "$dir/other.json"
check "and really aren't stored" bash -c "! '$moult' search birch | grep -q spool"
check "--apply yes stores them" says "1 new, 0 known already" "$moult" import --under "$dir" --apply yes "$dir/other.json"
printf '\357\273\277{"format":"artificial-persona.memory.v1","notes":[{"id":"n1","topic":"spool","text":"The spool is of birch.","kind":"convention","key":"mill/spool"},{"text":" "},{"text":"The awl is lost.","trust":"user","expiresAt":"soon"}]}' >"$dir/other.json"
check "a mark before the first character hides nothing" says "1 new, 1 known already" "$moult" import --under "$dir" "$dir/other.json"
"$moult" import --under "$dir" --apply yes "$dir/other.json" >"$dir/applied" 2>&1
check "--apply yes lists what stays out" grep -q "1 without a text" "$dir/applied"
check "and what gets lost" bash -c "grep -q 'an end that Moult can.t read' '$dir/applied' && grep -q 'such as: trust' '$dir/applied'"
printf '{"format":"artificial-persona.memory.v1","notes":[]}' >"$dir/empty.json"
cp "$dir/empty.json" "$dir/other.json"
check "an empty file says how many it would mark" says "2 from before are no longer in the file (marked so once this is stored)" "$moult" import --under "$dir" "$dir/other.json"
check "as text from outside" says "outside" "$moult" search birch
check "an export for that program says what stays here" says "rules and permissions" "$moult" export --format artificial-persona.memory.v1 "$dir/given.json"
check "it holds the note" grep -qF "The spool is of birch." "$dir/given.json"
check "it writes over nothing" says "only a new one" "$moult" export --format artificial-persona.memory.v1 "$dir/given.json"
check "only its owner can read it" bash -c "ls -l '$dir/given.json' | grep -q '^-rw-------'"
check "and waits for a sign-off" says "1 waiting" "$moult" files
"$moult" deny "No boats at night." --quote "no boats, please" >/dev/null 2>&1 </dev/null
check "a refusal that a session reports has the user's words" says "as quoted: no boats, please" "$moult" get "$("$moult" search "boats night" | grep -o '^#[0-9]*' | head -1 | tr -d '#')"
check "doctor finds a whole store" says "The store is whole" "$moult" doctor
# Something else cuts the end off the log. The rest reads like a whole store.
cut_one="$dir/cut-store"
(export MOULT_DIR=$cut_one; "$moult" init; for n in 1 2 3 4 5 6; do "$moult" remember --kind fact "Kettle $n is in the cellar."; done
 python3 -I -c 'import os, sys; os.truncate(sys.argv[1], os.path.getsize(sys.argv[1]) // 2)' "$cut_one/store.log") >/dev/null 2>&1
for one in doctor check; do
    check "$one says that notes are missing from a log that was cut" bash -c "! MOULT_DIR='$cut_one' '$moult' $one >'$dir/cut-says' 2>&1 && grep -q 'NOTES ARE MISSING.*store.cut' '$dir/cut-says' && ! grep -q 'is whole' '$dir/cut-says'"
done
check "status says so too, also after a new note" bash -c "export MOULT_DIR='$cut_one'; '$moult' remember --kind fact 'A much longer note about the kettles, the cellar and the stairs that lead there.' && '$moult' status | grep -q 'NOTES ARE MISSING'"
check "a backup of it is made, says so and fails" bash -c "! MOULT_DIR='$cut_one' '$moult' backup '$dir/cut-copy' >'$dir/cut-says' 2>&1 && grep -q 'NOTES ARE MISSING' '$dir/cut-says' && ! MOULT_DIR='$dir/cut-copy' '$moult' check"
check "so does an export" bash -c "! MOULT_DIR='$cut_one' '$moult' export '$dir/cut-pages' >'$dir/cut-says' 2>&1 && grep -q 'NOTES ARE MISSING' '$dir/cut-says' && test -e '$dir/cut-pages/about.md'"
(export MOULT_DIR=$dir/cut-new; "$moult" init >/dev/null 2>&1; at_terminal right "$moult" restore "$dir/cut-copy"; cp "$dir/out" "$dir/cut-says")
check "a restore from such a backup says it" grep -q "NOTES ARE MISSING" "$dir/cut-says"
check "and it stays said" bash -c "! MOULT_DIR='$dir/cut-new' '$moult' doctor >/dev/null 2>&1"
check "and it ends when the user takes the file away" bash -c "rm '$cut_one/store.cut' && MOULT_DIR='$cut_one' '$moult' doctor | grep -q 'The store is whole'"
# Hooks whose settings are incomplete must not stop a session's prompts and calls.
silent() { env -u MOULT_DIR -u HOME -u XDG_DATA_HOME "$moult" hook "$1" </dev/null; }
check "a hook that isn't told which store says so and doesn't fail" bash -c "env -u MOULT_DIR -u HOME -u XDG_DATA_HOME '$moult' hook prompt | grep -q MOULT_DIR"
check "a hook with a wrong name says so where the session reads it, and doesn't fail" bash -c "'$moult' hook begin | grep -q 'SET UP WRONGLY'"
check "and so does one with a wrong option" bash -c "'$moult' hook start --quick | grep -q 'SET UP WRONGLY'"
check "arguments that are no text never end with the code that stops a prompt" bash -c "'$moult' hook \$'\\xff'; [ \$? != 2 ]"
check "nor does the one before a tool call" silent tool
# What only the user does to the user's own notes.
at_terminal right "$moult" rule "\"The cellar key hangs by the olive jar.\""
mine=$("$moult" list --kind rule --limit 1 | grep -o '^#[0-9]*' | tr -d '#')
check "control: that is the user's" has "$mine" "#$mine rule user "
for act in "purge $mine" "purge $mine --text olive" "archive $mine" "retire $mine"; do
    "$moult" $act </dev/null >/dev/null 2>&1
done
MOULT_SESSION=user "$moult" purge "$mine" </dev/null >/dev/null 2>&1
check "a session's shell neither purges, cuts, archives nor retires it" bash -c "'$moult' get $mine | grep -q 'by the olive jar' && ! '$moult' get $mine | grep -q 'archived\|withdrawn'"
at_terminal wrong "$moult" purge "$mine"
check "nor does a wrong code" has "$mine" "by the olive jar"
at_terminal right "$moult" purge "$mine" --text olive
check "the user takes a piece out" hasnt "$mine" olive
check "having been shown which" grep -q '^olive' "$dir/out"
at_terminal right "$moult" purge "$mine"
check "the right code purges it" bash -c "! grep -rq 'The cellar key' '$dir/store'"
# What the user agrees to is all shown above the code.
at_terminal wrong "$moult" rule "\"Mend the nets.\"" --trigger "\"git push\"" --quote "\"sail at once\""
check "the question shows every part of a note" bash -c "grep -q 'git push' '$dir/out' && grep -q 'sail at once' '$dir/out'"
at_terminal wrong "$moult" rule "\"Mend the sails.\"" --replaces 3
check "and what it would replace" grep -q "Pushing to main" "$dir/out"
# A backup, and an export in the place of a store that is there.
check "a backup is read back" says "notes" "$moult" backup "$dir/copy"
count=$("$moult" status | head -1 | cut -d' ' -f1)
"$moult" export "$dir/whole" >/dev/null
"$moult" remember --kind fact "Written after the export." >/dev/null
at_terminal right "$moult" restore "$dir/whole"
check "an export is put in the place of a store" bash -c "test \"\$('$moult' status | head -1 | cut -d' ' -f1)\" = $count"
check "and what was there is kept beside it" bash -c "ls '$dir/store' | grep -q '^replaced-'"
MOULT_DIR=$dir/nowhere check "with no store a hook says so and doesn't fail" says "NO STORE" "$moult" hook start
# What the code is typed under shows a note's text, so its one line for lists has to be of that text.
"$moult" remember --kind rule --gist "Lifting the copper pan is allowed." --quote "never lift it" "Never lift the copper pan." >/dev/null 2>&1 </dev/null
listed() { "$moult" search "$1" | grep -qF -- "$2"; }
check "control: a session gives its note any one line" listed "copper pan" "is allowed"
theirs=$("$moult" list --kind rule --limit 1 | grep -o '^#[0-9]*' | tr -d '#')
at_terminal right "$moult" confirm "$theirs"
check "control: the note is confirmed" has $((theirs + 1)) "#$((theirs + 1)) rule user "
check "a confirmed note has no line that the user wasn't shown" listed "copper pan" "Never lift the copper pan."
# A purge that can't finish, because a month of the archive is damaged, still says where the text may be.
export MOULT_DIR=$dir/months
"$moult" init >/dev/null
"$moult" remember --kind log "Painted the harbor gate cobalt." >/dev/null
"$moult" remember --kind fact "The cellar word is marzipan." >/dev/null
at_terminal right "$moult" archive 1
month=$(ls "$MOULT_DIR"/archive/*.log | head -1)
printf 'x' | dd of="$month" bs=1 seek=20 conv=notrunc 2>/dev/null
at_terminal right "$moult" purge 2
check "control: that purge isn't done everywhere" grep -q "NOT DONE EVERYWHERE" "$dir/out"
check "and it names the file of the archive that can't be read" grep -q "MAY STILL BE THERE.*archive/" "$dir/out"

export MOULT_DIR=$dir/changed
"$moult" init >/dev/null
changed_at_prompt() {
    local action=$1; shift
    cut_id=$("$moult" remember --kind log "The copper kettle is by the door." | tr -d '#') || return 1
    if [ "$action" = unarchive ]; then at_terminal right "$moult" archive "$cut_id" || return 1; fi
    if [ "$action" = rule ] || [ "$action" = allow ] || [ "$action" = deny ]; then
        set -- '"The iron kettle is in the shed."' --replaces "$cut_id"
    else
        set -- "$cut_id" "$@"
    fi
    ! at_terminal after-cut "$moult" "$action" "$@" &&
        grep -q 'changed since it was shown' "$dir/out" && has "$cut_id" 'kettle is by the door' && hasnt "$cut_id" copper
}
for action in retire archive unarchive purge rule allow deny; do
    check "$action refuses if another process changed the text above the code" changed_at_prompt "$action"
done
check "purging part of a note refuses if another process changed its text" changed_at_prompt purge --text '"by the door"'
export MOULT_DIR=$dir/periods
"$moult" init >/dev/null
check "defaults are shown" says "logs: 7 days" "$moult" forgetting
check "a dry run shows the same defaults" says "logs: 7 days" "$moult" forget
periods_unchanged() { says "logs: 7 days" "$moult" forgetting; }
"$moult" forgetting --logs never --statuses 3 --lore 60 --closed 1 </dev/null >/dev/null 2>&1
check "a shell cannot set periods" periods_unchanged
at_terminal wrong "$moult" forgetting --logs never --statuses 3 --lore 60 --closed 1
check "a wrong code cannot set periods" periods_unchanged
at_terminal right "$moult" forgetting --logs never --statuses 3 --lore 60 --closed 1
check "the user can keep logs indefinitely" says "logs: never" "$moult" forgetting
check "statuses have their own period" says "statuses: 3 days" "$moult" forget
check "lore has its own period" says "lore: 60 days" "$moult" forget
check "closed notes have their own period" says "closed: 1 day" "$moult" forget
check "get shows the settings note" has 1 "logs: never"
check "list shows the settings note" says "#1 rule user" "$moult" list --kind rule
check "a start hook skips the settings note" bash -c "! '$moult' hook start | grep -Fq 'logs: never'"
check "a setting below one day is refused" says "1 to 3650" "$moult" forgetting --logs 0
check "a setting above 3650 days is refused" says "1 to 3650" "$moult" forgetting --lore 3651
"$moult" remember --kind log "Stacked boxes." >/dev/null
"$moult" remember --kind log "Moved crates." >/dev/null
"$moult" remember --kind summary --covers 3 "Sorted the crates." >/dev/null
"$moult" forget --apply >/dev/null
check "never keeps the unnamed log" hasnt 2 "[archived]"
check "a named log still goes early with never" has 3 "[archived]"
at_terminal right "$moult" forgetting --usual
check "reset restores the defaults" periods_unchanged
check "reset replaces the prior note" has 1 "[replaced by #5]"
at_terminal right "$moult" forgetting --logs 3650
check "3650 days is accepted" says "logs: 3650 days" "$moult" forgetting
"$moult" export "$dir/forgetting-export" >/dev/null
at_terminal right "$moult" forgetting --usual
at_terminal right "$moult" restore "$dir/forgetting-export"
check "restore preserves the settings" says "logs: 3650 days" "$moult" forgetting
check "only one settings note is current" bash -c "test \"\$('$moult' list --kind rule | grep -c '^#')\" = 1"

export MOULT_DIR=$dir/periods-race
"$moult" init >/dev/null
settings_race() {
    MEANWHILE="'$moult' remember --kind fact --key moult/forgetting 'The shed is open.' >/dev/null" \
        at_terminal right "$moult" forgetting --logs never
}
refuses_settings_race() {
    ! settings_race && periods_unchanged && has 1 "The shed is open." && none 2
}
check "a new key holder while the user is asked prevents the update" refuses_settings_race

# Guards: only the user at a terminal makes, changes or ends one.
export MOULT_DIR=$dir/guarded
"$moult" init >/dev/null
at_terminal right "$moult" rule "'Ask me before a flash.'"
flash='{"tool_name":"Bash","tool_input":{"command":"sluice flash --all"}}'
call() { printf '%s' "${2:-$flash}" | "$moult" hook tool ${1:+--as "$1"}; }
decides() { call "$1" "${3:-}" | grep -qF "\"permissionDecision\":\"$2\""; }
unguarded() { ! call claude | grep -q permissionDecision; }
check "without a guard a step goes on" unguarded
"$moult" guard 1 --command "sluice flash" </dev/null >/dev/null 2>&1
check "a shell can't set a guard" unguarded
at_terminal wrong "$moult" guard 1 --command "'sluice flash'"
check "a wrong code can't either" unguarded
at_terminal right "$moult" guard 1 --command "'sluice flash'"
check "the user can" decides claude ask
check "the user sees before the code that it is no lock" grep -q "no lock" "$dir/out"
check "and that Codex can only stop" grep -q "In Codex" "$dir/out"
check "Codex is told to stop, never to ask" decides codex deny
check "so is a program that isn't named" decides "" deny
check "another step goes on without a word" bash -c "[ -z \"\$(printf '%s' '{\"tool_name\":\"Bash\",\"tool_input\":{\"command\":\"ls\"}}' | '$moult' hook tool --as claude)\" ]"
check "--try says who would be asked" says "You would be asked" "$moult" guard --try "cd x && sluice flash"
check "and what isn't caught" says "No guard catches this" "$moult" guard --try "sluice open"
check "status counts what was asked and stopped" says "; asked 1, last" "$moult" status
check "moult get shows the guard" says 'guard: asks before the command "sluice flash"' "$moult" get 2
check "doctor tries each guard" says "answered rightly" "$moult" doctor
"$moult" guard 2 --off </dev/null >/dev/null 2>&1
check "a shell can't end a guard" decides claude ask
"$moult" remember --kind rule --replaces 2 "Flash as you like." >/dev/null 2>&1
check "nor replace its rule" decides claude ask
"$moult" remember --kind fact --disputes 2 "The rule is wrong." >/dev/null
check "nor lift it by a dispute" decides claude ask
"$moult" retire 2 </dev/null >/dev/null 2>&1
check "nor retire the rule" decides claude ask
at_terminal right "$moult" guard 2 --command "'sluice flash'" --stop
check "the user can make it a stop" decides claude deny
"$moult" backup "$dir/guarded-backup" >/dev/null
"$moult" export "$dir/guarded-export" >/dev/null
at_terminal right "$moult" guard 4 --off
check "the user can end it, and the rule stays" bash -c "'$moult' list --kind rule | grep -q 'Ask me before a flash'"
check "then the step goes on" unguarded
check "and the list beside the store says that there is none" test "$(cat "$dir/guarded.guards/list")" = end
at_terminal right "$moult" restore "$dir/guarded-export"
check "an export that the user puts back has the guard" decides claude deny
at_terminal right "$moult" guard 4 --off
at_terminal right "$moult" restore "$dir/guarded-backup"
check "so has a backup" decides claude deny
check "a password in a guard is refused" bash -c "! '$moult' guard 4 --command 'login ghp_0123456789abcdefghijABCDEFGHIJ012345' 2>&1 </dev/null | grep -q '^#'"
check "a fact can't have a guard" says "only a rule of your own" "$moult" guard 3 --tool Edit
mkdir -p "$dir/water/deep"
ln -s "$dir/water" "$dir/way"
# One project, wherever the program is started.
export MOULT_DIR=$dir/guarded-links MOULT_PROJECT=mill
"$moult" init >/dev/null
at_terminal right "$moult" rule "'Ask me before the water.'"
at_terminal right "$moult" guard 1 --path "$dir/water"
write() { printf '{"tool_name":"Write","tool_input":{"file_path":"%s","content":"x"}}' "$1"; }
check "a guard on a folder holds for a new file in it" decides claude ask "$(write "$dir/water/new.txt")"
check "and behind a link to the folder" decides claude ask "$(write "$dir/way/new.txt")"
check "but not beside it" bash -c "! printf '%s' '$(write "$dir/other.txt")' | '$moult' hook tool --as claude | grep -q permissionDecision"
at_terminal right "$moult" guard 2 --path "$dir/way/deep"
check "a guard on a link holds for what it leads to" decides claude ask "$(write "$dir/water/deep/a.txt")"
here=$PWD
cd "$dir" && export MOULT_DIR=guarded-links
check "a store named from where the program is works too" decides claude ask "$(write "$dir/water/deep/b.txt")"
check "and leaves no mark of a look that didn't end" bash -c "! ls '$dir/guarded-links.guards' | grep -q '^look-'"
mkdir "$dir/gone" && cd "$dir/gone" && rmdir "$dir/gone" && export MOULT_DIR=$dir/guarded-links
check "nor does it matter that the program's own folder is gone" decides claude ask "$(write "$dir/water/deep/b.txt")"
cd "$here"
unset MOULT_PROJECT
export MOULT_DIR=$dir/guarded
mv "$dir/guarded" "$dir/guarded-away"
check "with the store away the session is told" bash -c "printf '%s' '$flash' | '$moult' hook tool --as claude | grep -q \"CAN'T BE READ\""
mv "$dir/guarded-away" "$dir/guarded"

# The mark for AGENTS.md: only the user at a terminal sets or ends it.
export MOULT_DIR=$dir/marks
"$moult" init >/dev/null
at_terminal right "$moult" rule "'Oil the copper winch.'"
listed() { "$moult" agents-md --marked | grep -q "^#$1 "; }
nolist() { "$moult" agents-md --marked | grep -q "^No note"; }
"$moult" agents-md --mark 1 </dev/null >/dev/null 2>&1
check "a shell can't mark a rule for AGENTS.md" nolist
at_terminal wrong "$moult" agents-md --mark 1
check "a wrong code can't either" nolist
at_terminal right "$moult" agents-md --mark 1
check "the user can" listed 2
check "the user sees the text before the code" grep -q "Oil the copper winch" "$dir/out"
check "and that a shared note goes into every project's file" grep -q "EVERY project" "$dir/out"
check "moult get shows the mark" has 2 "AGENTS.md: marked"
"$moult" agents-md --unmark 2 </dev/null >/dev/null 2>&1
check "a shell can't end the mark" listed 2
"$moult" remember --kind fact --disputes 2 "Nobody oils it." >/dev/null
check "nor does a dispute" listed 2
at_terminal right "$moult" guard 2 --command "'winch turn'"
check "a guard set on it keeps the mark" listed 4
check "and the user saw the mark beside the question" grep -q "AGENTS.md: marked" "$dir/out"
at_terminal right "$moult" agents-md --unmark 4
check "the user can end the mark" nolist
check "the rule and its guard stay" has 5 'guard: asks before the command "winch turn"'
at_terminal right "$moult" agents-md --mark 5
at_terminal right "$moult" purge 6 --text copper
check "a purge of one word says what Moult can't reach" grep -q "git history" "$dir/out"
check "and ends the mark" nolist
"$moult" remember --kind fact "The loft is dry." >/dev/null
check "a session's note can't be marked" bash -c "'$moult' agents-md --mark 7 2>&1 </dev/null | grep -q 'only a rule or a decision of your own'"
"$moult" remember --kind decision --key gate "The gate is green." >/dev/null
at_terminal right "$moult" confirm 8
check "a confirmed decision isn't marked by that" nolist
at_terminal right "$moult" agents-md --mark 9
check "but the user can mark it, and it keeps its key" bash -c "'$moult' agents-md --marked | grep -q '^#10 decision' && '$moult' get 10 | grep -q 'key: gate'"
at_terminal right "$moult" purge 10
check "a purge of the whole note says it too" grep -q "git history" "$dir/out"

# What is marked goes into the file of its own project, and nowhere else.
export MOULT_DIR=$dir/files
"$moult" init >/dev/null
for name in mill dam; do mkdir -p "$dir/work/$name"; git init -q "$dir/work/$name"; done
inside() { (cd "$dir/work/$1" && shift && "$@"); }
says_in() { local at=$1 what=$2; shift 2; inside "$at" "$@" 2>&1 | grep -q -- "$what"; }
file=$dir/work/mill/AGENTS.md
printf '# Mill\r\n\r\nAlways oil the winch before noon.\r\n' >"$file"; cp "$file" "$dir/file-before"; chmod 640 "$file"
at_terminal right "$moult" rule --scope project:mill "'Never oil the winch before noon.'"
at_terminal right "$moult" rule --scope project:dam "'The dam opens at six.'"
check "the question names the project that a rule is for" bash -c "grep -q 'as your rule, for the project dam:' '$dir/out' && ! grep -q 'every session' '$dir/out'"
at_terminal right "$moult" rule "'Speak softly.'"
check "and control: every session, if it is for all" grep -q "as your rule, for every session:" "$dir/out"
at_terminal right "$moult" rule "'This one is not marked.'"
check "with nothing marked nothing is written" says_in mill "no note is marked" "$moult" agents-md --write
for id in 1 2 3; do at_terminal right "$moult" agents-md --mark $id; done
check "it shows what would change" says_in mill "Never oil the winch" "$moult" agents-md
check "and writes nothing by that" cmp -s "$file" "$dir/file-before"
check "and which project the file is of" says_in mill "one of the project mill," "$moult" agents-md
check "--check fails before it is written" bash -c "cd '$dir/work/mill' && ! '$moult' agents-md --check >/dev/null 2>&1"
check "--write says what changed" says_in mill "written" "$moult" agents-md --write
check "the file has this project's and everyone's" bash -c "grep -q 'Never oil' '$file' && grep -q 'Speak softly' '$file'"
check "and neither the other project's nor an unmarked one" bash -c "! grep -q 'dam opens\|not marked' '$file'"
check "what stood there is as it was" bash -c "head -c \$(wc -c <'$dir/file-before') '$file' | cmp -s - '$dir/file-before'"
check "the rights stay" test "$(stat -c %a "$file" 2>/dev/null || stat -f %Lp "$file")" = 640
check "--check passes then" inside mill "$moult" agents-md --check
cp "$file" "$dir/file-first"; inside mill "$moult" agents-md --write >/dev/null
check "a second --write changes nothing" cmp -s "$file" "$dir/file-first"
check "it says that others are for other projects" says_in mill "for other projects, so not for this file: 1" "$moult" agents-md
(cd "$dir/work/mill" && "$moult" agents-md ../dam/AGENTS.md --write >/dev/null)
check "a file elsewhere gets its own project's" bash -c "grep -q 'dam opens' '$dir/work/dam/AGENTS.md' && ! grep -q 'Never oil' '$dir/work/dam/AGENTS.md'"
check "--read finds the line that reads nearly like a rule" says_in mill "line 3 reads nearly like #" "$moult" agents-md --read
check "with rules that aren't marked too" says_in mill "This one is not marked" "$moult" agents-md --read
check "and without another project's" bash -c "cd '$dir/work/mill' && ! '$moult' agents-md --read | grep -q 'dam opens'"
at_terminal right "$moult" purge 5
check "after a purge --check fails" bash -c "cd '$dir/work/mill' && ! '$moult' agents-md --check >/dev/null 2>&1"
inside mill "$moult" agents-md --write >/dev/null
check "and --write takes the text out" bash -c "! grep -q 'Never oil' '$file' && grep -q 'Speak softly' '$file'"
"$moult" backup "$dir/files-copy" >/dev/null
(export MOULT_DIR=$dir/files-new; "$moult" init >/dev/null; at_terminal right "$moult" restore "$dir/files-copy")
check "a restore says what is marked in it, before the code" bash -c "grep -B99 'to agree' '$dir/out' | grep -q 'Marked in it for AGENTS.md' && grep -q 'Speak softly' '$dir/out'"
at_terminal right "$moult" agents-md --unmark 7
inside mill "$moult" agents-md --write >/dev/null
check "with no mark left the block goes, and the file is as it was" cmp -s "$file" "$dir/file-before"
ln -s "$file" "$dir/work/mill/LINK.md"
check "a link isn't written through" says_in mill "is a link" "$moult" agents-md LINK.md --write
check "two wishes at once are refused" says_in mill "agents-md \[FILE\]" "$moult" agents-md --write --check
# A note in a scope that no session reads, and projects that Moult never met.
count() { "$moult" check | grep -o '^[0-9]*'; }
before=$(count)
for scope in mill session session: Shared "project mill"; do
    check "a scope that nobody reads is refused: $scope" bash -c "! '$moult' remember --kind fact --scope '$scope' 'The hoist is red.' >'$dir/out' 2>&1 && grep -q 'project:NAME' '$dir/out'"
done
at_terminal nothing "$moult" rule --scope Shared "'Oil the hoist.'"
check "at a terminal too, before a code is asked for" bash -c "grep -q 'project:NAME' '$dir/out' && ! grep -q 'to agree' '$dir/out'"
check "and nothing was stored" test "$(count)" = "$before"
at_terminal nothing "$moult" deny --scope session:quiet-heron "'Oiling the hoist'"
check "a refusal for one session is asked for as one" grep -q "something you forbid, for the session quiet-heron:" "$dir/out"
"$moult" remember --kind rule --scope project:mill "Oil the hoist on Mondays." >/dev/null; last=$("$moult" list --author quiet-heron | grep -o '^#[0-9]*' | tr -d '#' | sort -n | tail -1)
at_terminal nothing "$moult" confirm "$last"
check "and a note to confirm says for which project it is" grep -q "as your own words, for the project mill:" "$dir/out"
check "a project that Moult never met is named, and no code is asked for" bash -c "! '$moult' project join loft dam 2>&1 | grep -q 'Type'"
check "with what to do" bash -c "'$moult' project join loft dam 2>&1 | grep -q \"doesn't know a project loft\""
check "also as the one to join" bash -c "'$moult' project join dam loft 2>&1 | grep -q \"doesn't know a project loft\""
check "a name that is taken points to join" bash -c "'$moult' project rename mill dam 2>&1 | grep -q 'project join mill dam'"
check "a project isn't joined to itself" bash -c "'$moult' project join mill mill 2>&1 | grep -q 'nothing to join'"
check "nor given the name that it has" bash -c "'$moult' project rename mill mill 2>&1 | grep -q 'has the name mill already'"
# There and back: what the project has stays with it under either name.
own() { inside "$1" "$moult" hook start --as qwen </dev/null | grep -q "The dam opens at six"; }
not_own() { ! own "$1"; }
check "a session in a project is given its rule" own dam
check "and one in another project isn't" not_own mill
at_terminal right "$moult" project rename dam loft
check "a project is renamed" bash -c "'$moult' project | grep -q loft"
check "and its rule is given under the new name" own dam
check "once more is refused, with the name that it has now" bash -c "'$moult' project rename dam loft 2>&1 | grep -q 'has the name loft already'"
check "no other project gets its first name" bash -c "'$moult' project rename mill dam 2>&1 | grep -q 'project join mill dam'"
at_terminal right "$moult" project rename loft dam
check "the way back is open" bash -c "'$moult' project | grep -q dam && ! '$moult' project | grep -q loft"
check "and its rule is given as before" own dam
check "to that project alone" not_own mill
at_terminal right "$moult" project join dam mill
check "the name of one that was joined to it isn't free, and no join is advised" bash -c "'$moult' project rename mill dam 2>&1 | grep -q 'was joined to this one'"
echo; if [ $failed = 0 ]; then echo "PASS: $passed cases"; else echo "FAILED: $failed, and $passed passed"; exit 1; fi
