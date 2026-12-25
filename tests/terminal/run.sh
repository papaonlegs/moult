#!/bin/bash
# What a person at a terminal can do and a session's shell can't.
#
#   tests/terminal/run.sh ./moult
#
# It needs bash and `script`, which gives a command a terminal of its own.
set -u
moult=$(realpath "${1:?which program?}")
dir=$(mktemp -d) || exit 2
trap 'rm -rf "$dir"' EXIT
export MOULT_DIR=$dir/store MOULT_SESSION=quiet-heron
passed=0; failed=0
check() { # label, command...
    local label=$1; shift
    if "$@" >/dev/null 2>&1; then passed=$((passed + 1)); echo "ok   $label"; else failed=$((failed + 1)); echo "FAIL $label"; fi
}
# Runs a command in a terminal and types what `answer` makes of the code shown.
at_terminal() { # right|wrong|nothing, command...
    local how=$1; shift
    local in=$dir/in out=$dir/out; rm -f "$in" "$out"; mkfifo "$in"; : >"$out"
    script -qec "$*" /dev/null <"$in" >"$out" 2>&1 &
    local job=$!
    exec 9>"$in"
    for _ in $(seq 100); do grep -q "to agree:" "$out" && break; kill -0 $job 2>/dev/null || break; sleep 0.05; done
    local code; code=$(grep -o 'Type [0-9]*' "$out" | tail -1 | cut -d' ' -f2)
    case $how in
        right) echo "$code" >&9 ;;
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
check "a refused note says only why" bash -c "! '$moult' rule 'Knock.' --key gate 2>&1 </dev/null | grep -q 'stored as reported'"
check "status names what was written as the user" says "Pushing to main" "$moult" status
check "a hook gives the user's words" says "Pushing to main" "$moult" hook start
check "status says who was told" says "quiet-heron: yes" "$moult" status
at_terminal right "$moult" rule "--trigger" "\"git push\"" "\"Ask before a push.\""
check "and who wasn't told the latest" says "quiet-heron: NO" "$moult" status
check "the next prompt tells it" says "Ask before a push." "$moult" hook prompt
check "a rule with a trigger comes before a call that fits" bash -c "echo '{\"tool_name\":\"Bash\",\"tool_input\":{\"command\":\"git push\"}}' | '$moult' hook tool | grep -q 'Ask before a push'"
"$moult" export "$dir/page" >/dev/null
check "an export holds every note" grep -rqF "The car is in the shed." "$dir/page"
check "a session can't put a store in place of another" says "needs you at a terminal" "$moult" restore "$dir/page"
printf '# Barn\n\nThe owl is back.\n' >"$dir/barn.md"
check "a file is imported" says "1" "$moult" import --under "$dir" "$dir/barn.md"
check "and listed by its name" says "owl is back" "$moult" list --from barn.md
check "and waits for a sign-off" says "1 waiting" "$moult" files
"$moult" deny "No boats at night." --quote "no boats, please" >/dev/null 2>&1 </dev/null
check "a refusal that a session reports has the user's words" says "as quoted: no boats, please" "$moult" get "$("$moult" search "boats night" | grep -o '^#[0-9]*' | head -1 | tr -d '#')"
check "doctor finds a whole store" says "The store is whole" "$moult" doctor
# Hooks whose settings are incomplete must not stop a session's prompts and calls.
silent() { env -u MOULT_DIR "$moult" hook "$1" </dev/null; }
check "a hook that isn't told which store says so and doesn't fail" bash -c "env -u MOULT_DIR '$moult' hook prompt | grep -q MOULT_DIR"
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
# Search by meaning, with a made-up model if the program that makes one is given.
says_not() { local what=$1; shift; ! "$@" 2>&1 | grep -qF -- "$what"; }
"$moult" remember --kind fact "The heron nests by the sluice." >/dev/null
check "without a model the state is by words" says "search: by words" "$moult" status
check "and only by words" says_not "and meaning" "$moult" status
check "there is nothing to update" says "no model for search by meaning" "$moult" meaning update
check "a file that isn't the published model isn't installed" says "this isn't the published model" "$moult" meaning install /dev/null /dev/null
check "and the state stays by words" says "search: by words" "$moult" status
check "a word too many is refused" says "meaning takes" "$moult" meaning update now
if [ -n "${2:-}" ]; then
    kill=$(realpath "$2")
    "$kill" model "$MOULT_DIR"
    check "with one, the state says how many notes have no numbers" bash -c "'$moult' status | grep -q '^search: by words and meaning (made-up, [1-9][0-9]* notes without numbers)'"
    check "an update makes them" says " 0 dropped, " "$moult" meaning update
    check "and then none is missing" says "(made-up, 0 notes without numbers)" "$moult" status
    check "a note without the word is found and marked" says "[by meaning]" "$moult" search sluice --limit 5
    check "one with the word isn't" bash -c "'$moult' search sluice --limit 5 | head -1 | grep '^#' | grep -vq 'by meaning'"
    check "asked for words, a search gives only these" says_not "[by meaning]" "$moult" search --words sluice
    check "control: it gives them" says "nests by" "$moult" search --words sluice
    check "what a purge names doesn't include the vocabulary" says_not "meaning/" "$moult" purge "$("$moult" list --limit 1 | grep -o '^#[0-9]*' | tr -d '#')"
    check "the state says how often what meaning found was read" says "times a note was found by meaning only: 0 shown to an agent, 0 then read" "$moult" status
    check "and how often what it brought to the front was" says "times a note came into the first five through meaning: 0 shown to an agent, 0 then read" "$moult" status
    "$moult" remember --kind fact "The option --words is for words alone." >/dev/null
    check "after -- an option's name is the query" bash -c "'$moult' search --limit 5 -- --words | grep -q 'is for words alone'"
    check "and it doesn't turn the option on" says "[by meaning]" "$moult" search --limit 5 -- --words
    check "before it, it does" says_not "[by meaning]" "$moult" search --words --limit 5 -- --words
    check "the option given twice is refused" says "given twice" "$moult" search --words --words sluice
    check "and an option that wants a value takes it" says "no such" "$moult" search --words --wrds sluice
    printf x >>"$MOULT_DIR/meaning/model"
    check "a damaged model is said, beside the answer and not in it" bash -c "'$moult' search kettle 2>&1 >/dev/null | grep -q 'by meaning is off'"
    check "and in the state" says "is damaged" "$moult" status
    check "a hook doesn't say so" says_not "by meaning" "$moult" hook start
    check "it can be taken away" says "words only" "$moult" meaning remove
    check "and then it is off" says_not "meaning" "$moult" status
fi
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
echo; if [ $failed = 0 ]; then echo "PASS: $passed cases"; else echo "FAILED: $failed, and $passed passed"; exit 1; fi
