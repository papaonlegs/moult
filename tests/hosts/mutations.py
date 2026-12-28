"""Plant one change at a time and require a regression to fail for each."""
from pathlib import Path
import subprocess
import sys


PROJECT = ["bash", "tests/hosts/projects.sh"]
HISTORY = ["python3", "tests/hosts/history.py"]
SESSIONS = ["python3", "tests/hosts/sessions.py"]
RETRY = ["python3", "tests/hosts/retry.py"]
RULES = ["python3", "tests/hosts/rules.py"]
REMOTE = ["python3", "tests/hosts/remote.py"]
BINARY = "bazel-bin/cli/moult"

MUTATIONS = [
    ("project checksum uses the basename", "store/src/projects.rt",
     "let key = checksum(identity);\n        if let Some(project)",
     "let key = checksum(base);\n        if let Some(project)", PROJECT),
    ("origin retains the login", "cli/src/project.rt",
     "let authority = authority.rsplit_once('@').map(|(_, host)| host).unwrap_or(authority);",
     "let authority = authority;", PROJECT),
    ("later project notes leak into shared history", "store/src/projects.rt",
     ".is_none_or(|(_, end)| *end == 0 || id < *end)",
     ".is_none_or(|(_, _)| true)", HISTORY),
    ("a server drops its name lock at startup", "store/src/runs.rt",
     "lock: if server { Some(lock) } else { None }, watch: None",
     "lock: None, watch: None", SESSIONS),
    ("a hook ignores its server's live slot", "store/src/runs.rt",
     "                if server {\n                    return Ok(None);",
     "                if !server {\n                    return Ok(None);", SESSIONS),
    ("the retry window is zero seconds", "store/src/retry.rt",
     "now.saturating_sub(recorded) < 10 * 60",
     "now.saturating_sub(recorded) < 0", RETRY),
    ("a retry treats a replaced note as current", "store/src/retry.rt",
     "Previous::Replaced(id, head.replaced_by)",
     "Previous::Holds(id)", RETRY),
    ("a retry reports a dispute as a closing", "store/src/retry.rt",
     "Previous::Disputed(id)\n        } else",
     "Previous::Closed(id)\n        } else", RETRY),
    ("key addition skips the prior copy", "store/src/credentials.rt",
     "    replace(dir, BEFORE, keys.as_slice())?;\n    credentials.push(credential);",
     "    credentials.push(credential);", REMOTE),
    ("failed hooks omit the rule notice", "setup/src/remote.rt",
     "Moult can't be reached. Rules you were given still hold; there may be newer ones. Tell the user.",
     "Moult can't be reached. Tell the user.", REMOTE),
    ("a hook that is unsure of the names leaves out the rules", "cli/src/main.rt",
     "        out.insert_str(0, UNSURE);", "        out = String::from(UNSURE);", RULES),
    ("the server stays with the conversation that ended", "mcp/src/lib.rt",
     "        if lease.valid() {", "        if lease.valid() || lease.run != 0 {", SESSIONS),
    ("a resumed conversation counts as a new run", "store/src/runs.rt",
     "            (old.run, old.project)", "            (new_run()?, old.project)", SESSIONS),
    ("a name given by the user is numbered", "store/src/runs.rt",
     "        if self.fixed {", "        if self.fixed && self.base.is_empty() {", SESSIONS),
    ("a backup leaves the list of projects behind", "store/src/lib.rt",
     "        projects::copy_list(self.dir.as_str(), dir)?;\n", "", RULES),
    ("a write that was stopped blocks the credentials for good", "store/src/credentials.rt",
     "    match fs::remove_file(scratch.as_str()) {\n        Ok(()) => {}",
     "    match fs::metadata(scratch.as_str()).map(|_| ()) {\n        Ok(()) => {}", REMOTE),
    ("a numbered name is taken though it has notes", "store/src/projects.rt",
     "|| number > 1 && names.number(format!(\"project:{}\", name).as_str()) != 0 {", "|| number > 1 && names.number(\"\") != 0 {", RULES),
    ("Claude Code's own installer isn't known", "store/src/runs.rt",
     "parts.next() == Some(\"versions\") &&", "parts.next() == Some(\"version\") &&", SESSIONS),
    ("one of two projects takes a shared rule away from the other", "store/src/projects.rt",
     "p.split != 0 && id < p.split && p.base.as_str() == base", "p.split != 0 && id > p.split && p.base.as_str() == base", HISTORY),
    ("conversations on one key share what they were told", "store/src/hooks.rt",
     "    if talk.is_empty() {", "    if talk.len() < 1000 {", REMOTE),
    ("writes from a clock that was ahead count on", "store/src/credentials.rt",
     "*at <= now && now.saturating_sub(*at) < 60", "now.saturating_sub(*at) < 60", REMOTE),
    ("a remote hook needs the list of projects", "cli/src/remote.rt",
     "Action::Hook { .. } => Registry::for_hook(store, name).scope,",
     "Action::Hook { .. } => Registry::read(store).map_err(failed)?.named(name).scope,", REMOTE),
    ("a network with an address in it is taken", "store/src/credentials.rt",
     "&& is_network(bytes.as_slice(), length)", "", REMOTE),
]


def main():
    numbers = [int(word) for word in sys.argv[1:]] or range(1, len(MUTATIONS) + 1)
    failed = []
    for number in numbers:
        label, filename, old, new, test = MUTATIONS[number - 1]
        path = Path(filename)
        intact = path.read_bytes()
        source = intact.decode()
        if source.count(old) != 1:
            raise SystemExit(f"Mutation {number} no longer matches {filename}")
        try:
            path.write_text(source.replace(old, new))
            print(f"{number}: {label}", flush=True)
            built = subprocess.run(["bazel", "build", "--jobs=2", "//cli:moult"],
                                   capture_output=True, text=True)
            if built.returncode:
                print(f"{number}: BUILD FAILED ({label})", flush=True)
                print(built.stdout, built.stderr, sep="", flush=True)
                failed.append(number)
                continue
            result = subprocess.run([*test, BINARY], capture_output=True, text=True, timeout=150)
            if result.returncode == 0:
                failed.append(number)
                print(f"{number}: SURVIVED ({label})", flush=True)
            else:
                print(f"{number}: CAUGHT ({label})", flush=True)
                print(result.stdout, result.stderr, sep="", flush=True)
        finally:
            path.write_bytes(intact)
    if failed:
        raise SystemExit(f"Unverified mutations: {failed}")


if __name__ == "__main__":
    main()
