"""Build test-only faults in an expendable checkout, then activate one per case."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


MUTATIONS = [
    ("CLI get forgets the reader", "cli/src/main.rt",
     '            notes.gave_answer(variable("MOULT_SESSION").unwrap_or(String::new()).as_str(), text.as_str());\n            say(text.as_str());',
     '            if !@ { notes.gave_answer(variable("MOULT_SESSION").unwrap_or(String::new()).as_str(), text.as_str()); }\n            say(text.as_str());',
     "test_two_sessions"),
    ("Treat resume as a fresh session", "cli/src/main.rt",
     '&& fresh_session(input.as_str()) {',
     '&& (fresh_session(input.as_str()) || (@ && input.contains("resume"))) {',
     "test_start_and_reset"),
    ("Treat clear as a continuation", "cli/src/main.rt",
     '            reset_given(dir, session);',
     '            if !@ || !input.contains("clear") { reset_given(dir, session); }',
     "test_start_and_reset"),
    ("Drop notices from MCP replies", "mcp/src/lib.rt",
     'changed_notice(self.dir.as_str(), self.name(), moult_core::HOOK_CAP)',
     'changed_notice(self.dir.as_str(), if @ { "" } else { self.name() }, moult_core::HOOK_CAP)',
     "test_handoff"),
    ("Fail to record what was already told", "store/src/given.rt",
     '    write_told(dir, session, told.as_slice());\n    out',
     '    if !@ { write_told(dir, session, told.as_slice()); }\n    out',
     "test_handoff"),
    ("Name 11 changes instead of 12", "store/src/given.rt",
     '    for (i, change) in fresh.iter().take(MOST_SAID).enumerate() {',
     '    let limit = if @ { MOST_SAID - 1 } else { MOST_SAID };\n'
     '    for (i, change) in fresh.iter().take(limit).enumerate() {',
     "test_bounded"),
    ("Tell a writer about its own change", "store/src/given.rt",
     'if ids.contains(&change.id) && !told.contains(change) {\n            told.push(*change);',
     'if !@ && ids.contains(&change.id) && !told.contains(change) {\n            told.push(*change);',
     "test_own"),
    ("Use old changes after a store commit", "store/src/given.rt",
     'if want.trim_end() != stamp {',
     'if !@ && want.trim_end() != stamp {',
     "test_interrupted_publication"),
    ("Mix purge with withdrawal", "store/src/given.rt",
     'out.push_str(format!("#{} {}", change.id, change.kind).as_str());',
     'let kind = if @ && change.kind == "purged" { "withdrawn" } else { change.kind };\n'
     '        out.push_str(format!("#{} {}", change.id, kind).as_str());',
     "test_purge"),
    ("Drop user attribution at the prompt", "store/src/hooks.rt",
     'if change.kind == "replaced" || change.kind == "withdrawn" || change.kind == "purged" {',
     'if !@ && (change.kind == "replaced" || change.kind == "withdrawn" || change.kind == "purged") {',
     "test_user_records"),
    ("Ignore triggered rules before a tool", "store/src/hooks.rt",
     'if fires(note, call.as_str()) && !is_expired(&note.body, now) {',
     'if !@ && fires(note, call.as_str()) && !is_expired(&note.body, now) {',
     "test_standing_rule"),
    ("Forget the status already shown by get", "store/src/given.rt",
     '    if !known.is_empty() {',
     '    if !@ && !known.is_empty() {',
     "test_first_read_of_old_note"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-cases", action="store_true")
    parser.add_argument("mutations", nargs="*", type=int)
    args = parser.parse_args()
    originals = {}
    selected = []
    try:
        for n, (label, filename, before, after, case) in enumerate(MUTATIONS, 1):
            if args.mutations and n not in args.mutations:
                continue
            path = Path(filename)
            source = path.read_text()
            originals.setdefault(path, source)
            assert source.count(before) == 1, (label, filename)
            flag = f'(std::env::var("MOULT_TEST_MUTATION").is_ok_and(|which| which.as_str() == "{n}"))'
            path.write_text(source.replace(before, after.replace("@", flag), 1))
            selected.append((n, label, case))

        build = ["bazel", "build", "//cli:moult"]
        if args.with_cases:
            build = ["bazel", "test", "//cli:moult", "//tests/cases:cases_test", "//tests/core:core_cases_test"]
        subprocess.run(build, check=True)
        failures = []
        for n, label, case in selected:
            result = subprocess.run(
                [sys.executable, "tests/given/run.py", "bazel-bin/cli/moult", f"Cases.{case}"],
                env={**os.environ, "MOULT_TEST_MUTATION": str(n)},
                capture_output=True, text=True,
            )
            if result.returncode != 1 or "AssertionError" not in result.stderr:
                failures.append(n)
                print(f"{n}. {label}: mutation not caught\n{result.stdout}{result.stderr}", flush=True)
                continue
            failure = result.stderr.split("AssertionError:", 1)[-1].split("\n\n", 1)[0]
            print(f"{n}. {label}: {case} caught it ({failure.strip()})", flush=True)
        if failures:
            raise SystemExit(f"Did not catch mutations {failures}")
    finally:
        for path, source in originals.items():
            path.write_text(source)


if __name__ == "__main__":
    main()
