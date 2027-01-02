"""Plant one fault at a time, build the program with it, and require a suite to fail.

    tests/hosts/mutations.py [NUMBER...]     those faults, or all
    tests/hosts/mutations.py --part 2/9      every ninth one, from the second on
    tests/hosts/mutations.py --part 2/9 --added FILE    the same of those alone that FILE,
                                             an older mutations.py, doesn't have as they are
    tests/hosts/mutations.py --part 2/9 --others FILE   and of all the others
                                             (a fault is its five fields here; if only its
                                             suite changed, it is one of the others)
    tests/hosts/mutations.py --look          only whether each still fits the source

It changes files of the source and puts them back, so use a copy of your own. A suite
has to pass first without any fault: one that always fails would catch everything.
Where a proof is named instead of a suite, the build has to fail at that proof.
Where one of the inner cases is named, //tests/cases is built, too, and that case has to
fail. Nothing else counts there: no failed build, no crash, no other case.
BUILD is the command that builds //cli:moult, if it isn't `bazel build`.
"""
import importlib.util
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile


PROJECT = ["bash", "tests/hosts/projects.sh"]
HISTORY = ["python3", "tests/hosts/history.py"]
SESSIONS = ["python3", "tests/hosts/sessions.py"]
RETRY = ["python3", "tests/hosts/retry.py"]
DISPUTED = ["python3", "tests/hosts/disputed.py"]
TOGETHER = ["python3", "tests/hosts/together.py"]
RULES = ["python3", "tests/hosts/rules.py"]
REMOTE = ["python3", "tests/hosts/remote.py"]
HTTP = ["python3", "tests/hosts/http.py"]
GIVEN = ["python3", "tests/given/run.py"]
SWAPPED = ["python3", "tests/hosts/swapped.py"]
AGENTS_MD = ["python3", "tests/hosts/agents_md.py"]
PLUGIN = ["python3", "tests/hosts/plugin.py"]
GOOSE = ["python3", "tests/hosts/goose.py"]
LISTS = ["python3", "tests/hosts/lists.py"]
SHOWN = ["python3", "tests/hosts/shown.py"]
RESTORES = ["python3", "tests/hosts/restores.py"]
SUGGESTIONS = ["python3", "tests/hosts/suggestions.py"]
BRIEFING = ["python3", "tests/hosts/briefing.py"]
START = ["python3", "tests/hosts/start.py"]
COPIES = ["python3", "tests/hosts/copies.py"]
EDGES = ["python3", "tests/hosts/edges.py"]
HOLDS = ["python3", "tests/hosts/holds.py"]
STATUS = ["python3", "tests/hosts/status.py"]
SETUP = ["bash", "tests/setup/run.sh"]
TERMINAL = ["bash", "tests/terminal/run.sh"]
# A fault that the build itself has to refuse, at the proof that is named beside this.
PROOF = "proof"
# A fault that only an inner case can see, of the store, which sets the clock, or of the
# core. The case that has to fail is named beside this, by the whole text that it prints.
CASES = "cases"
CORE = "core"
# For each: what is built, the program and where its cases stand.
INSIDE = {
    CASES: ("//tests/cases:cases", "bazel-bin/tests/cases/cases", "tests/cases/src"),
    CORE: ("//tests/core:core_cases", "bazel-bin/tests/core/core_cases", "tests/core/src"),
}
LEAST_FREE_GB = 5
BINARY = "bazel-bin/cli/moult"

WAITING = ["python3", "tests/hosts/waiting.py"]
PAGE = ["python3", "tests/hosts/page.py"]
UPDATE = ["python3", "tests/hosts/update.py"]
CHECKS = ["python3", "tests/hosts/checks.py"]
HELD_BEFORE = """        let Some((mut file, name)) = begin(folder.as_str())? else {
            continue;
        };
        let path = format!("{}/{}", folder, name);
        if let Err(why) = fill(notes, ask, &mut file)"""
HELD_AFTER = """        notes.refresh()?;
        let page = sheet(&gathered(notes, ask)?);
        let Some((mut file, name)) = begin(folder.as_str())? else {
            continue;
        };
        let path = format!("{}/{}", folder, name);
        if false {
            fill(notes, ask, &mut file)?;
        }
        if let Err(why) = file.write_all(page.as_bytes()).map_err(|why| Error::Io(why.kind()))"""

MUTATIONS = [
    ("a dispute is told as if it ended the user's rule", "store/src/given.rt",
     'if head.trust.is_user() { "questioned" } else if',
     'if head.trust.is_user() { "disputed" } else if', GIVEN),
    ("the mark casts doubt on the user's rule", "core/src/show.rt",
     "        if head.trust.is_user() {\n            out.push_str(if line.expired",
     "        if head.trust.is_user() && line.expired {\n            out.push_str(if line.expired", GIVEN),
    ("a new session doesn't hear of the question", "store/src/hooks.rt",
     "        out.push_str(asked.as_str());\n", "        let _ = asked;\n", GIVEN),
    ("a refusal for one project is hidden", "store/src/hooks.rt",
     "note.head.kind != Kind::Correction && !forbids {", "note.head.kind != Kind::Correction {", RULES),
    ("a rule that still holds in one project counts as replaced", "store/src/projects.rt",
     "if history.show(&mut there) && moult_core::is_current(&there.head) {", "if moult_core::is_current(&there.head) {", RULES),
    ("a replacement elsewhere is news where the rule still holds", "store/src/given.rt",
     'change.kind != "replaced" || !holding.contains(&change.id)', 'change.kind != "replaced" || change.id != 0 || holding.is_empty()', RULES),
    ("a second setup forgets the project of Hermes", "cli/src/setup.rt",
     "    if call.project.is_none() && !undo {", "    if call.project.is_none() && undo {", RULES),
    ("project checksum uses the basename", "store/src/projects.rt",
     "let key = checksum(identity);\n        // Only what goes by its place",
     "let key = checksum(base);\n        // Only what goes by its place", PROJECT),
    ("origin retains the login", "cli/src/project.rt",
     "let authority = authority.rsplit_once('@').map(|(_, host)| host).unwrap_or(authority);",
     "let authority = authority;", PROJECT),
    ("later project notes leak into shared history", "store/src/projects.rt",
     ".is_none_or(|end| end == 0 || head.id < end)",
     ".is_none_or(|_| true)", HISTORY),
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
     "p.split != 0 && (id < p.end() && p.base", "p.split != 0 && (id > p.end() && p.base", HISTORY),
    ("conversations on one key share what they were told", "store/src/hooks.rt",
     "    if talk.is_empty() {", "    if talk.len() < 1000 {", REMOTE),
    ("writes from a clock that was ahead count on", "store/src/credentials.rt",
     "*at <= now && now.saturating_sub(*at) < 60", "now.saturating_sub(*at) < 60", REMOTE),
    ("a remote hook needs the list of projects", "cli/src/remote.rt",
     "Action::Hook { .. } => Registry::for_hook(store, name).scope,",
     "Action::Hook { .. } => Registry::read(store).map_err(failed)?.named(name).scope,", REMOTE),
    ("a network with an address in it is taken", "store/src/credentials.rt",
     "&& is_network(bytes.as_slice(), length)", "", REMOTE),
    ("sessions share one mark while the store is busy", "cli/src/main.rt",
     "            session::stray(input.as_str())", "            0", RULES),
    ("a web page's request is taken", "cli/src/serve.rt",
     "let clean = refused_host_or_origin(head, self.hosts.as_slice()).is_none();", "let clean = true;", HTTP),
    ("whatever is shown counts as a credential", "store/src/credentials.rt",
     "if constant_time_eq(key.id.as_bytes(), wanted.as_bytes()) {", "if !key.id.is_empty() || constant_time_eq(key.id.as_bytes(), wanted.as_bytes()) {", HTTP),
    ("the credential itself is kept", "store/src/credentials.rt",
     'fingerprint: String::from("HTTP")', "fingerprint: shown.clone()", HTTP),
    ("the client's project goes before the credential's", "cli/src/serve.rt",
     "if ticket.who.project.is_empty() {", "if request.head.header(\"moult-project\").is_some() {", HTTP),
    ("a hook takes half an answer for a whole one", "setup/src/http.rt",
     "bytes.get(from..from.checked_add(length?)?)?", "bytes.get(from..)?", HTTP),
    ("a fault in ~/.ssh ends a revocation", "cli/src/remote.rt",
     """                    },
                    Err(why) => faults.push(format!("{}: {}", place, why)),""", """                    },
                    Err(why) => return Err(Stop::Failed(why)),""", HTTP),
    ("the user's prompt goes over HTTP", "cli/src/far.rt",
     "input = conversation(name, given.as_str()).into_bytes();", "input = given.into_bytes();", HTTP),
    ("a server's answer is passed on as it came", "cli/src/far.rt",
     "say(from_afar(name, when, text.as_str()).as_str())", "say(text.as_str())", HTTP),
    ("a hook reads a credential that others can read", "cli/src/far.rt",
     "info.permissions().mode() & 0o077 != 0", "info.permissions().mode() & 0o007 == 0o007", HTTP),
    ("the server starts without a credential", "cli/src/serve.rt",
     "if count == 0 {", "if count > 1000 {", HTTP),
    ("one address may take every connection", "cli/src/serve.rt",
     "config.max_per_source = Some(8);", "config.max_per_source = None;", HTTP),
    ("a call passes for the one before it", "mcp/src/lib.rt",
     "                Ok(()) => Ok(notes.in_run(self.run())),", "                Ok(()) => Ok(notes),", HTTP),
    ("the server doesn't see what others wrote", "mcp/src/lib.rt",
     "Some(mut notes) => match notes.refresh() {",
     "Some(mut notes) => match if self.remote.is_some() { Ok(()) } else { notes.refresh() } {", HTTP),
    ("the server goes on with a store that a backup replaced", "mcp/src/lib.rt",
     "Err(_) => match Notes::open(self.dir.as_str()) {\n                    Ok(notes) => Ok(notes.in_run(self.run())),",
     "Err(_) => match Ok::<Notes, Error>(notes) {\n                    Ok(notes) => Ok(notes.in_run(self.run())),", HTTP),
    ("what a caller does itself is news to it", "mcp/src/lib.rt",
     "        opened.watch(self.marks().as_str());\n", "", HTTP),
    ("callers wait behind the one who waits", "cli/src/serve.rt",
     "start.elapsed() >= Duration::from_millis(TURN)", "start.elapsed() >= Duration::from_secs(TURN)", HTTP),
    ("a link in the place of the credentials is followed", "store/src/credentials.rt",
     "if is_same(&info, &after) && is_regular(&info, owner, private) && is_regular(&after, owner, private) {",
     "if is_regular(&info, owner, private) && after.uid() == owner {", SWAPPED),
    ("a log that somebody cut passes for whole", "store/src/rules.rt",
     "was != is || is != still || left >= length", "was != is || is != still || left < length", TERMINAL),
    ("a backup of a cut store passes for whole", "store/src/lib.rt",
     "        rules::pass_cut(self.dir.as_str(), dir)?;\n", "", TERMINAL),
    ("setup takes another store's server for this one", "setup/src/programs.rt",
     "call_of(found).is_some_and(|there| Some(there) == call_of(own.server(\"claude\", \"\").as_str()))",
     "call_of(found).is_some()", SETUP),
    ("an agent's note may have the mark", "core/src/published.rt",
     "    if !draft.channel.is_user() {\n        return false;\n    }\n", "", (PROOF, "published-may_publish")),
    ("a file gets another project's notes", "core/src/published.rt",
     "&& in_reach(note, scopes) &&", "&& (in_reach(note, scopes) || !scopes.is_empty()) &&", AGENTS_MD),
    ("a confirmed note keeps the mark", "store/src/lib.rt",
     "        // The mark for AGENTS.md is set by a question of its own.\n        body.published = false;\n", "", AGENTS_MD),
    ("an imported page brings a mark", "core/src/bring.rt",
     "    body.source = source_of(file, piece);\n", "    body.source = source_of(file, piece);\n    body.published = piece.text.contains(\"\\\"published\\\":true\");\n", AGENTS_MD),
    ("a block without an end reaches to the end of the file", "core/src/block.rt",
     "[(Mark::Begin, line, _, _)] => Err(Broken::NoEnd(*line)),",
     "[(Mark::Begin, line, start, _)] => Ok(Cut { from: *start, to: file.len(), lines: Some((*line, *line)), leads: false, ends: true, open: None }),", AGENTS_MD),
    ("a link in the place of AGENTS.md is followed", "cli/src/block.rt",
     "let about = match fs::symlink_metadata(path) {", "let about = match fs::metadata(path) {", AGENTS_MD),
    ("AGENTS.md isn't read again before it is replaced", "cli/src/block.rt",
     "if read_file(path)? != *was {", "if false {", AGENTS_MD),
    ("AGENTS.md gets the notes of the folder where the user is", "cli/src/project.rt",
     '    let Some(place) = canonical(folder).and_then(place_of) else {', '    let Some(place) = place() else {', AGENTS_MD),
    ("MOULT_PROJECT decides whose notes go into a file", "cli/src/project.rt",
     '    let Some(place) = canonical(folder).and_then(place_of) else {', '    if let Some(name) = variable("MOULT_PROJECT") {\n        return Ok(registry.named(name.as_str()));\n    }\n    let Some(place) = canonical(folder).and_then(place_of) else {', AGENTS_MD),
    ("a file lacks the notes of a project that was joined to its own", "store/src/published.rt",
     '    history.add_scopes(&mut out);\n', '', AGENTS_MD),
    ("a mark that the user ended goes on in a project that was told apart", "store/src/published.rt",
     "            if may_have_mark(head) && is_current(head) {", "            if may_have_mark(head) {", AGENTS_MD),
    ("no project's guard acts for a hook that isn't told its folder", "store/src/guards.rt",
     '    if session == UNPLACED {\n', '    if session == UNPLACED && session.is_empty() {\n', PLUGIN),
    ("a session's name lets the common package take its own folder for the project", "cli/src/main.rt",
     'args.option("--as") == Some(PLUGIN) && args.option("--project").is_none() &&', 'args.option("--as") == Some(PLUGIN) && args.option("--project").is_none() && variable("MOULT_SESSION").is_none() &&', PLUGIN),
    ("the common package's hook doesn't say that a guard stops", "cli/src/main.rt",
     "say(only_stops(looked.text.as_str()).as_str());", "say(only_stops(\"\").as_str());", PLUGIN),
    ("a store that was cut writes AGENTS.md all the same", "cli/src/agents.rt",
     "if let Some(line) = cut_line(folder(args)?.as_str()) {", "if let Some(line) = cut_line(folder(args)?.as_str()).filter(|_| false) {", AGENTS_MD),
    ("Goose is told to stop in a word that it doesn't obey", "core/src/guard.rt",
     '"goose" => stops_with(answer.as_str(), "block"),', '"goose" => stops_with(answer.as_str(), "deny"),', GOOSE),
    ("a long text goes by before the code", "cli/src/terminal.rt",
     "const ROWS: usize = 18;", "const ROWS: usize = 100000;", SHOWN),
    ("a tool hook goes by the folder's name while the list of projects can't be read", "store/src/guards.rt",
     "    let is_lost = is_list_lost(dir);\n    let (reader, folder)", "    let is_lost = is_list_lost(dir) && dir.is_empty();\n    let (reader, folder)", LISTS),
    ("a restore doesn't show what goes", "store/src/compare.rt",
     "there.iter().filter(|one| lacks(coming.as_slice(), *one))", "there.iter().filter(|one| lacks(coming.as_slice(), *one) && one.id == u64::MAX)", RESTORES),
    ("a guard is forgotten once its number is given again", "store/src/guards.rt",
     "if is_known && !one.lost {", "if view.heads.iter().any(|head| head.id == one.id) || is_known {", RESTORES),
    ("a cut store still gives the user's permissions", "store/src/rules.rt",
     "} else if !((damaged || cut) && grant) {", "} else if !(damaged && grant || cut && false) {", RESTORES),
    ("without a connection nobody hears that a step wasn't checked", "setup/src/remote.rt",
     "        sentence.push_str(NOT_CHECKED);\n", "        let _ = NOT_CHECKED;\n", REMOTE),
    ("over HTTP a guard that couldn't look is silent", "store/src/hooks.rt",
     "let mut out = warned(dir, Some(&rules), session, project, input, now);", "let mut out = String::new();", HTTP),
    ("similar notes come from every project", "mcp/src/lib.rt",
     "let near = notes.similar(saved.id, later, scopes, history)", "let near = notes.similar(saved.id, later, &Vec::new(), history)", EDGES),
    ("a repository inside of a project has none of its guards", "cli/src/main.rt",
     "project::around(dir, told.as_deref())\n            };\n            // The look may leave",
     "project::around(dir, told.as_deref()).into_iter().take(0).collect()\n            };\n            // The look may leave", EDGES),
    ("a doubt puts a reported refusal aside", "core/src/show.rt",
     "!head.trust.is_user() && head.spoken\n}", "!head.trust.is_user() && head.spoken && head.id == 0\n}", EDGES),
    ("a file of the same name elsewhere marks these notes as gone", "store/src/lib.rt",
     "if here.is_none() || place == here {\n            out.insert(row.id);", "if here.is_none() || place != Some(SEVERAL) {\n            out.insert(row.id);", EDGES),
    ("a pattern in a path is taken for a name", "core/src/guard.rt",
     "if call.unsure.iter().any(|one| may_be(wanted.as_str(), from_root, one)) {", "if call.unsure.iter().any(|one| may_be(wanted.as_str(), from_root, one)) && paths && !paths {", EDGES),
    ("others may read the folder of the guards' list", "store/src/guards.rt",
     "fs::Permissions::from_mode(0o700)", "fs::Permissions::from_mode(0o755)", EDGES),
    ("the name of a link may run over a line end", "core/src/block.rt",
     "    if has_definition(text) {", "    if has_definition(text) && !text.contains('\\n') {", EDGES),
    ("setup's check passes with the hooks switched off", "cli/src/setup.rt",
     "        if let Some(why) = switched_off(text.as_str(), plan.name) {", "        if let Some(why) = switched_off(text.as_str(), plan.name).filter(|_| false) {", EDGES),
    ("undo takes the user's comments along", "setup/src/jsonc.rt",
     "    if !inner.is_empty() || has_comment(front) || has_comment(back) {", "    if false && (!inner.is_empty() || has_comment(front) || has_comment(back)) {", EDGES),
    ("a restore compares its lines and not what they say", "store/src/compare.rt",
     "other.fields == one.fields && other.guard == one.guard", "other.said == one.said", RESTORES),
    ("a guard that goes isn't compared", "store/src/compare.rt",
     "other.fields == one.fields && other.guard == one.guard", "other.fields == one.fields", RESTORES),
    ("a rule at the end of a long list isn't shown", "store/src/compare.rt",
     "[Kind::Rule, Kind::Permission, Kind::Correction].contains(&note.head.kind);", "note.head.kind == Kind::Permission;", RESTORES),
    ("whose earlier notes a project reads isn't compared", "store/src/projects.rt",
     'format!("{}", p.split), format!(', 'String::new(), format!(', RESTORES),
    ("words that a shell fills in are made without a bound", "core/src/guard.rt",
     "if names.saturating_add(left.len()).saturating_add(out.len()) > WAYS {", "if names == usize::MAX {", EDGES),
    ("what is over the bound counts as nothing", "core/src/guard.rt",
     "if !is_json(word) && !call.unsure.contains(&Unsure::Any) {", "if !is_json(word) && call.unsure.contains(&Unsure::Any) {", EDGES),
    ("a bare pattern is no path", "core/src/guard.rt",
     "call.paths.is_empty() && call.unsure.is_empty())", "call.paths.is_empty())", EDGES),
    ("trying a guard hides what it can't tell", "cli/src/guard.rt",
     "    if caught.is_empty() && unsure.is_empty() {", "    if caught.is_empty() {", EDGES),
    ("a doubted rule gets the words for a permission", "core/src/show.rt",
     "if head.kind == Kind::Permission && !line.denied {", "if head.kind != Kind::Permission || !line.denied {", EDGES),
    ("the rules wait for whoever holds a lock", "store/src/given.rt",
     "if start.elapsed() >= Duration::from_millis(400) {", "if start.elapsed() >= Duration::from_secs(3600) {", HOLDS),
    ("a link to the store has guards of its own", "store/src/guards.rt",
     "    beside(led(dir).as_str())\n", "    beside(dir)\n", HOLDS),
    ("a mark of damage outlives the damage", "store/src/rules.rt",
     'Some(line) if line.starts_with("of ") => stamp_of(dir).trim_end() == line,', 'Some(line) if line.starts_with("of ") => stamp_of(dir).trim_end() == line || true,', HOLDS),
    ("an empty file of the store passes for a busy one", "store/src/rules.rt",
     "            if is_damage(&why) {", "            if is_damage(&why) && dir.is_empty() {", HOLDS),
    ("a line of the user's text can stand like an entry", "core/src/show.rt",
     'out.push_str("\\n    ");', 'out.push_str("\\n");', HOLDS),
    ("braces in quotes are filled in", "core/src/guard.rt", "if still && !here.contains('{') {", "if still && here.contains('{') {", EDGES),
    ("a word in quotes hides the same one without", "core/src/guard.rt", "self.still.contains(word) && !self.filled.contains(word)", "self.still.contains(word)", EDGES),
    ("a variable inside of a name is passed over", "core/src/guard.rt", "    if says { Some(out) } else { None }\n", "    if says && out.is_empty() { Some(out) } else { None }\n", EDGES),
    ("a shell's text counts as a script", "core/src/guard.rt", '["python", "node",', '["bash", "python", "node",', EDGES),
    ("a guard's number is enough to know its rule", "store/src/guards.rt", "(self.made == 0 || self.made == recorded)", "(self.made <= recorded || recorded < self.made)", RESTORES),
    ("what a stopped restore left stays", "store/src/carry.rt", "                if file.try_lock().is_ok() && is_still(&file, name.as_str()) {\n                    take_away(ready);", "                if file.try_lock().is_ok() && now == 0 {\n                    take_away(ready);", RESTORES),
    ("a purge leaves the copy of a stopped restore", "cli/src/main.rt", "    clear_ready(folder(&args)?.as_str(), now());\n    let note = shown(&notes, id)?;", "    let note = shown(&notes, id)?;", RESTORES),
    ("a restore that still asks loses its copy", "store/src/carry.rt", "                if file.try_lock().is_ok() && is_still(&file, name.as_str()) {\n                    take_away(ready);", "                if file.try_lock().is_ok() || now > 0 {\n                    take_away(ready);", RESTORES),
    ("a guard ends with its rule without a word", "cli/src/main.rt", "        if body.guard.is_some() {\n            out.push_str(\"Its guard", "        if body.guard.is_none() {\n            out.push_str(\"Its guard", HOLDS),
    ("a backup goes in among other files", "store/src/lib.rt", "        if !carry::is_free(dir)? {\n            let has_store", "        if !carry::is_free(dir)? && dir.is_empty() {\n            let has_store", HOLDS),
    ("a wrong end of a note is none", "mcp/src/lib.rt", "Some(n) if n >= 0 && n < FAR => n as u64,\n                _ => return Err(String::from(UNTIL)),", "Some(n) if n >= 0 && n < FAR => n as u64,\n                _ => 0,", HOLDS),
    ("a place can look like a mark of the screen", "store/src/projects.rt", "    if !safe.is_empty() && safe.chars()", "    if safe.is_empty() || !safe.is_empty() || safe.chars()", RESTORES),
    ("a guard without a folder isn't named", "cli/src/guard.rt", "if !registry.has(name) {", "if !registry.has(name) && name.is_empty() {", LISTS),
    ("an export's last id is believed", "core/src/page.rt", "if last_id > LAST_ID || last > LAST_TIME {", "if last_id > LAST_ID && last > LAST_TIME {", HOLDS),
    ("a long query is looked for whole", "core/src/seek.rt", "const MOST: usize = 256;", "const MOST: usize = 1 << 30;", HOLDS),
    ("a session takes a credential's name", "store/src/runs.rt", "if !asks.fixed && asks.remote.contains(&name) {", "if asks.fixed && asks.remote.contains(&name) {", HOLDS),
    ("the preview shows whole lines", "cli/src/setup.rt", "text.push_str(changed(change.old", "text.push_str(moult_setup::programs::difference(change.old", HOLDS),
    ("a settings file's mode is cut by the umask", "cli/src/setup.rt", "fs::Permissions::from_mode(mode));\n    let written", "fs::Permissions::from_mode(mode & 0o755));\n    let written", HOLDS),
    ("a torn string in YAML is taken for names", "setup/src/yaml.rt", "|| is_torn(lines) {", "|| is_torn(&[]) {", HOLDS),
    ("marks in a TOML string count", "setup/src/toml.rt", "let within = open.quotes.is_some();", "let within = false;", HOLDS),
    ("a failed backup takes the guards beside it", "store/src/lib.rt", "if !guarded {", "if guarded || !guarded {", HOLDS),
    ("quotes hold after eval", "core/src/guard.rt", "self.now.again = self.now.again || word.as_str() == \"eval\";", "self.now.again = false;", EDGES),
    ("a name that poses as the user's has no mark", "core/src/show.rt", "if !head.trust.is_user() && poses(line.author.as_str()) {", "if head.trust.is_user() && poses(line.author.as_str()) {", HOLDS),
    ("a switch in one line isn't seen", "setup/src/toml.rt", "if inside.is_empty() && key == table && value.trim().starts_with(\"{\") {", "if !inside.is_empty() && key == table && value.trim().starts_with(\"{\") {", EDGES),
    ("the list says set up with the hooks off", "cli/src/setup.rt", "if set == plan.files.len() && off {", "if set == plan.files.len() && !off && off {", EDGES),
    ("a repository that gets an address is another place", "store/src/lib.rt", "Some(place) if Some(place) == former => here,", "Some(place) if Some(place) == former && here.is_none() => here,", EDGES),
    ("a session signs off the notes of another too", "store/src/carry.rt", "        if has_own {\n            ids = own;\n        }\n", "        let channel = if has_own { Trust::User } else { channel };\n", EDGES),
    ("a renewing setup drops what stands below the server", "setup/src/toml.rt", "    if !below.is_empty() {", "    if below.is_empty() && !below.is_empty() {", EDGES),
    ("a key in a joined project stays held", "store/src/projects.rt", "one != other && self.root(one) == self.root(other)", "one == other && self.root(one) == self.root(other)", HISTORY),
    ("setup writes into the folder it is called in", "cli/src/setup.rt", "if !plan.folder.starts_with(\"/\") {", "if plan.folder.is_empty() {", EDGES),
    ("undo takes a comment in a list of hooks along", "setup/src/jsonc.rt", "if is_empty { remove(text, path) } else { shorter }", "if is_empty || items_at(shorter.as_str(), path).is_empty() { remove(text, path) } else { shorter }", EDGES),
    ("setup says there already of a file that isn't clear", "setup/src/programs.rt", "if jsonc::is_unclear(json(out.as_str())?, path.as_slice()) {", "if !is_there(out.as_str(), entry) && jsonc::is_unclear(json(out.as_str())?, path.as_slice()) {", EDGES),
    ("the check keeps back why setup can't change a file", "cli/src/setup.rt", "    if there != all {\n        match applied", "    if there > all {\n        match applied", EDGES),
    ("doctor keeps back that others can read the store", "store/src/lib.rt", "about.mode() & 0o077 != 0)", "about.mode() & 0o077 != 0 && about.mode() == 0)", EDGES),
    ("conversations of one name fill the folder", "store/src/rules.rt", "let over = own.len().saturating_sub(MOST_TALKS);", "let over = own.len().saturating_sub(MOST_TALKS * 100);", HTTP),
    ("over HTTP each step is warned about while the list of projects can't be read", "store/src/guards.rt",
     "if is_lost && (is_unsure || guards.iter().any(|one| is_caught(one.guard(), &seen.call))) {", "if is_lost {", HTTP),
    ("a doubted refusal isn't to be relied on", "core/src/show.rt",
     "if head.kind == Kind::Permission && !line.denied {", "if head.kind == Kind::Permission {", EDGES),
    ("a session's promises push out what it is held to at the start", "core/src/hook.rt",
     "is_restriction(note.head.kind) == held {", "is_restriction(note.head.kind) != held {", EDGES),
    ("the user's rules of the first project end in a folder that was moved", "store/src/projects.rt",
     "if span.open.is_some() && is_live(head) { 0 } else { span.end }", "span.end", HISTORY),
    ("a permission of the first project counts in the second", "store/src/projects.rt",
     "if is_grant && !self.keeps(note) {", "if false {", HISTORY),
    ("a strict guard of the first project is forgotten when the notes can't be read", "store/src/guards.rt",
     "        out.append(&mut history.live_scopes());\n", "", HISTORY),
    ("a repository with its first address is another project", "cli/src/project.rt",
     "if repo.is_some() { own.clone()", "if false { own.clone()", HISTORY),
    ("a rule comes into the AGENTS.md of another repository", "store/src/published.rt",
     "        notes.retain(|note| history.keeps(note));\n", "", HISTORY),
    ("the rules of a project that was joined to the first one are left out", "store/src/projects.rt",
     "filter(|q| self.root(q.scope.as_str()) == first)", "filter(|q| q.scope.as_str() == first)", HISTORY),
    ("a rule of the second project takes the place of the first one's newer rule", "store/src/projects.rt",
     "|| takes(p) && self.root(", "|| false && takes(p) && self.root(", HISTORY),
    ("a decision that a restore takes back isn't compared", "store/src/projects.rt",
     'format!("{} {}", p.since, p.own)]));', "String::new()]));", HISTORY),
    ("the user isn't shown which older rules hold again", "cli/src/project.rt",
     "    if !returns.is_empty() {", "    if false {", HISTORY),
    ("a file beside the list that can't be read is passed over", "store/src/projects.rt",
     "        out.read_apart(dir)?;\n", "        let _ = out.read_apart(dir);\n", HISTORY),
    ("another repository at the same place is taken for the one that was there", "store/src/projects.rt",
     "project.identity == old && project.mark.as_str() == mark {", "project.identity == old {", HISTORY),
    ("the older rules that hold again are looked for in the file of the rules only", "cli/src/project.rt",
     "moult_store::read_whole_rules(dir)", "moult_store::read_rules(dir)", HISTORY),
    ("the user's word on a project leaves out those that were joined to it", "store/src/projects.rt",
     "p.is_open() && self.root(p.scope.as_str()) == scope &&", "p.is_open() && p.scope.as_str() == scope &&", HISTORY),
    ('a skipped matter comes back under its name', 'core/src/suggest.rt',
     'if old.is_skip && (is_named(old, new) || near) {',
     'if old.is_skip && near {', SUGGESTIONS),
    ('a skip holds for the session alone', 'core/src/suggest.rt',
     '        if old.is_skip && (',
     '        if old.is_skip && old.session == new.session && (', SUGGESTIONS),
    ('the same is offered by each session', 'core/src/suggest.rt',
     '        if old.project != new.project {\n            continue;',
     '        if old.project != new.project || old.session != new.session {\n            continue;', SUGGESTIONS),
    ('no limit for a session', 'core/src/suggest.rt',
     'mine >= MOST_OFFERS || here',
     'here', SUGGESTIONS),
    ('no limit for a project', 'core/src/suggest.rt',
     ' || here >= MOST_IN_PROJECT',
     '', SUGGESTIONS),
    ('a full list lets the next one in', 'core/src/suggest.rt',
     '} else if before.len() >= MOST_KEPT {',
     '} else if before.len() > MOST_KEPT {', SUGGESTIONS),
    ('skips go after 90 days', 'core/src/suggest.rt',
     'offer.is_skip || offer.at.saturating_add(KNOWN_FOR) > now',
     'offer.at.saturating_add(KNOWN_FOR) > now', SUGGESTIONS),
    ('offers never go', 'core/src/suggest.rt',
     'offer.is_skip || offer.at.saturating_add(KNOWN_FOR) > now',
     'offer.is_skip || offer.at > 0 || now == 0', SUGGESTIONS),
    ('the line can end its quotes', 'core/src/suggest.rt',
     'if c == \'"\' || c == \'`\' { \'\\\'\' } else { c }',
     'c', SUGGESTIONS),
    ('off counts as on', 'store/src/suggested.rt',
     'found.is_some_and(|found| found.is_on)',
     'found.is_some()', SUGGESTIONS),
    ('two sessions write the list at once', 'store/src/suggested.rt',
     '        if file.try_lock().is_ok() {',
     '        if file.try_lock().is_ok() || true {', SUGGESTIONS),
    ('a cut file counts as a whole one', 'store/src/suggested.rt',
     '    }\n    None\n}\n\nimpl Suggested',
     '    }\n    Some(Suggested { is_on, salt, offers })\n}\n\nimpl Suggested', SUGGESTIONS),
    ('a restore turns it on', 'store/src/suggested.rt',
     'if found.is_on && !is_on(dir) {',
     'if found.is_on && is_on(dir) && !found.is_on {', SUGGESTIONS),
    ('the text of an offer goes by the filter for secrets', 'mcp/src/lib.rt',
     'let text = cleaned(given[1]);',
     'let text = String::from(given[1]);', SUGGESTIONS),
    ('the tool is listed while it is off', 'mcp/src/lib.rt',
     '&& (!may_suggest || add(',
     '&& (add(', SUGGESTIONS),
    ('a start speaks of it while it is off', 'store/src/hooks.rt',
     'out.len().saturating_add(MAY_OFFER.len()) <= HOOK_CAP && is_on(dir) {\n        out.push_str',
     'out.len().saturating_add(MAY_OFFER.len()) <= HOOK_CAP {\n        out.push_str', SUGGESTIONS),
    ('it goes on without the code', 'cli/src/suggestions.rt',
     'if consent == Consent::Given {\n        switch',
     'if consent != Consent::NobodyThere {\n        switch', SUGGESTIONS),
    ('the list is cleared without the code', 'cli/src/suggestions.rt',
     '        Consent::Refused => return Err(Stop::Failed(String::from("the code wasn\'t typed, so nothing was changed"))),\n        Consent::NobodyThere',
     '        Consent::Refused => {}\n        Consent::NobodyThere', SUGGESTIONS),
    ("a restore doesn't say that it stays off", 'cli/src/suggestions.rt',
     '(Ok(Some(there)), false) if there.is_on =>',
     '(Ok(Some(there)), false) if !there.is_on =>', SUGGESTIONS),
    ("others' reports take all the room", 'core/src/brief.rt',
     'let half = rest / 2;',
     'let half = rest;', BRIEFING),
    ("the user's own rules share a round with what others reported", 'core/src/brief.rt',
     "    if piece.class.rank() < Class::Told.rank() {\n        return 0;", "    if piece.class.rank() < Class::Told.rank() {\n        return 1;", BRIEFING),
    ("others' news comes before the project's own notes", 'core/src/brief.rt',
     "    if piece.is_near { 2 } else { 3 }", "    if piece.is_near { 3 } else { 2 }", BRIEFING),
    ("what the user confirmed and is no rule comes after the project's news", 'core/src/brief.rt',
     "note.head.trust.is_user() || note.author.as_str() == me", "note.author.as_str() == me", BRIEFING),
    ("a report that fits the task has no place before others", 'core/src/brief.rt',
     "class.rank() == Class::Told.rank() && !asked", "class.rank() > Class::Found.rank() && !asked", BRIEFING),
    ("what is left free isn't given to the reports", 'core/src/brief.rt',
     "    let _ = take(pieces, &mut taken, rest, 1);", "    let _ = take(pieces, &mut taken, rest, 9);", BRIEFING),
    ("a start gives the names that other sessions chose", 'core/src/hook.rt',
     "if me.is_empty() || note.author.as_str() != me {\n        return String::new();", "if me.is_empty() && note.author.as_str() != me {\n        return String::new();", START),
    ("the project's line stands behind what others reported", 'core/src/hook.rt',
     "            Part::Fixed(Label::OthersReported) => true,\n", "", START),
    ("a start names notes of other projects", 'store/src/rules.rt',
     " || !scopes.iter().any(|one| one.as_str() == scope)", "", START),
    ("a start names what is replaced", 'store/src/rules.rt',
     "if history.allows(scope, head) && is_current(&history.head(scope, head)) {\n                if let Some(mut note) = self.get(head.id)? {\n                    if history.show(&mut note) && is_current(&note.head) && !is_expired",
     "if history.allows(scope, head) {\n                if let Some(mut note) = self.get(head.id)? {\n                    if history.show(&mut note) && !is_expired", START),
    ("`moult status` leaves the project's line out", 'store/src/hooks.rt',
     "        start = start.saturating_add(near.len());\n", "", START),
    ("a search offers words of other projects", 'store/src/lib.rt',
     "if !self.found(finder, &one)?.is_empty() {", "if true {", COPIES),
    ("a settings folder gets the system's rights", 'cli/src/setup.rt',
     "fs::DirBuilder::new().recursive(true).mode(0o700).create(", "fs::DirBuilder::new().recursive(true).create(", COPIES),
    ("a backup's store is written before the rest of it", 'store/src/lib.rt',
     "        self.lay_out(dir, texts)?;\n"
     "        // Last, so that a copy that was cut short holds no store and passes for none.\n"
     "        self.store.copy_to(dir, patience()).map_err(refusal)?;\n",
     "        shut(dir)?;\n"
     "        self.store.copy_to(dir, patience()).map_err(refusal)?;\n"
     "        self.lay_out(dir, texts)?;\n", COPIES),
    ("Qwen Code's switch for all hooks goes unseen", "setup/src/programs.rt",
     '"qwen" if is(&["disableAllHooks"], "true")', '"qwen" if is(&["disableAllHooks"], "never")', EDGES),
    ("Qwen Code gets no hook before a tool call", "setup/src/programs.rt",
     """                    servers(""),
                    call.nested("SessionStart", "start", name),
                    call.nested("UserPromptSubmit", "prompt", name),
                    call.nested("PreCompact", "compact", name),
                    call.nested("PreToolUse", "tool", name),
""",
     """                    servers(""),
                    call.nested("SessionStart", "start", name),
                    call.nested("UserPromptSubmit", "prompt", name),
                    call.nested("PreCompact", "compact", name),
""", SETUP),
    ("setup takes away what the user wants when Goose's hook fails", "setup/src/programs.rt",
     'is_moults_json(own.as_str(), item.as_str()) && is_strict(own.as_str())', 'is_moults_json(own.as_str(), item.as_str()) && is_strict(own.as_str()) && own.is_empty()', EDGES),
    ("Goose is set up for another machine, where it wouldn't obey a guard", "setup/src/programs.rt",
     '"goose" if call.remote.is_none() && call.far.is_none() => {', '"goose" if call.remote.is_none() || call.far.is_none() => {', EDGES),
    ("a hook for Moult that the user wrote is doubled in Kimi Code", "setup/src/programs.rt",
     "if toml::has_item(rest.as_str(), list) {", "if toml::has_item(rest.as_str(), list) && rest.is_empty() {", EDGES),
    ("taking Moult out of Kimi Code takes the user's hook along", "setup/src/toml.rt",
     "    out.push_str(items_in(block(text).unwrap_or(String::new()).as_str(), list).1.as_str());\n", "", EDGES),
    ("a restore's copy is there before its lock", "store/src/carry.rt",
     "        let (folder, held) = ready_folder(dir, \"restoring-\", now)?;\n",
     "        let folder = new_folder(dir, \"restoring-\", own_end().as_str(), now)?;\n"
     "        let held = fs::OpenOptions::new().write(true).create(true).open(held_name(folder.as_str()).as_str()).ok();\n"
     "        if let Some(file) = &held { let _ = file.try_lock(); }\n", COPIES),
    ("a restore goes on with a lock file that was taken away", "store/src/carry.rt",
     "Ok(()) if is_still(&file, name.as_str()) => Some(Some(file)),\n                    Ok(()) | Err(",
     "Ok(()) => Some(Some(file)),\n                    Err(", COPIES),
    ("one that looks for leftovers takes a newer restore's copy", "store/src/carry.rt",
     "if file.try_lock().is_ok() && is_still(&file, name.as_str()) {", "if file.try_lock().is_ok() {", COPIES),
    ("Vibe is set up for another machine, and wouldn't obey a guard", "setup/src/programs.rt",
     '"vibe" if call.remote.is_none() && call.far.is_none() => {', '"vibe" if call.remote.is_none() || call.far.is_none() => {', EDGES),
    ("setup takes away what the user wants when Vibe's hook fails", "setup/src/programs.rt",
     "if toml::has_strict(out.as_str(), list) {", "if toml::has_strict(out.as_str(), list) && out.is_empty() {", EDGES),
    ("a list of several lines hides the hooks that Kimi Code has in one value", "setup/src/toml.rt",
     "self.quotes.is_some() || self.brackets > 0", "self.quotes.is_some()", EDGES),
    ("a restore reads from a pipe in the archive of the backup", "store/src/carry.rt",
     "if depth == 0 { below.push(path); }", "if depth > 0 { below.push(path); }", RESTORES),
    ("the question says every session of a rule for one project", "cli/src/main.rt",
     'format!("for the project {}", safe(name, false))', 'format!("for every session{}", safe("", false))', TERMINAL),
    ("a briefing without a task doesn't say that nothing was looked up", "mcp/src/lib.rt",
     "if ask.query.trim().is_empty() {", "if ask.query.trim().is_empty() && !ask.query.is_empty() {", BRIEFING),
    ("a list of several lines hides that Codex has its hooks switched off", "setup/src/toml.rt",
     "        if in_value {\n            continue;\n        }\n        let line = line.split('#')", "        let line = line.split('#')", EDGES),
    ("setup switches a server on that the user switched off in Codex", "setup/src/toml.rt",
     '["enabled=false", "disabled=true"].contains(', '["enabled=never", "disabled=never"].contains(', EDGES),
    ("setup switches a server on that the user switched off in a JSON file", "setup/src/programs.rt",
     '[("disabled", "true"), ("enabled", "false")]', '[("disabled", "never"), ("enabled", "never")]', EDGES),
    ("setup switches a server on that the user switched off in a YAML file", "setup/src/programs.rt",
     '("disabled", ["true", "yes", "on"]), ("enabled", ["false", "no", "off"])', '("disabled", ["never", "yes", "on"]), ("enabled", ["never", "no", "off"])', EDGES),
    ("setup takes a line in a longer string for the program that is started", "setup/src/toml.rt",
     "Some(command) if !in_value => out.push(command),", "Some(command) if !in_value || !out.is_empty() || out.is_empty() => out.push(command),", EDGES),
    ("setup throws away what the user added to Moult's entry", "setup/src/programs.rt",
     "names.iter().any(|name| !written.contains(&name.as_str()))", "names.iter().any(|name| name.is_empty() && !written.contains(&name.as_str()))", EDGES),
    ("setup gives a hook back every step that the user had narrowed", "setup/src/programs.rt",
     "|| matcher(found) != matcher(value)", "|| matcher(found) != matcher(found)", EDGES),
    ("a table below Moult's hook is left to the hook before it", "setup/src/toml.rt",
     "|| is_mine && is_below;", "|| is_mine && is_below && list.is_empty();", EDGES),
    ("an entry with an addition counts as set up, whatever else it says", "setup/src/programs.rt",
     "is_moults_json(found, value) && wanted.iter().all(|name| same(name.as_str())) && IN_JSON.iter().all(|name| same(*name))", "is_moults_json(found, value)", EDGES),
    ("an entry in YAML that is narrowed to some tools counts as set up", "setup/src/programs.rt",
     '["matcher", "tools"].contains(&name.as_str()) || IN_YAML', '["matcher"].contains(&name.as_str()) || IN_YAML', EDGES),
    ("an address beside the command in JSON counts as set up", "setup/src/programs.rt",
     " && IN_JSON.iter().all(|name| same(*name))", "", EDGES),
    ("Antigravity's hook for another store counts as set up", "setup/src/programs.rt",
     " && wanted.iter().all(|name| same(name.as_str()))", "", EDGES),
    ("no near word is offered if a note of another project has the word itself", "core/src/seek.rt",
     "        for want in wanted.iter() {\n            near.push(", "        let known = self.index.vocabulary();\n        let wanted: Vec<Want> = wanted.into_iter().filter(|want| !known.contains(&want.text.as_str())).collect();\n        for want in wanted.iter() {\n            near.push(", COPIES),
    ("a search cuts a permission short and doesn't say so", "core/src/show.rt",
     "if line.all > 0 && [Kind::Rule,", "if line.all > 0 && line.expired && [Kind::Rule,", SHOWN),
    ("a session writes another's status", "store/src/lib.rt",
     "Post::Anothers => return Err(Error::AnothersStatus(previous)),", "Post::Anothers => {}", STATUS),
    ("a status that was left open is closed to others", "store/src/lib.rt",
     "if holder.is_some_and(|head| head.open) {", "if holder.is_some_and(|head| head.open && head.id == 0) {", STATUS),
    ("a session can't write below its own status", "store/src/lib.rt",
     "below.starts_with(\"/\")) {", "below.starts_with(\"//\")) {", STATUS),
    ("the user can't write at a session's status", "store/src/lib.rt",
     "if draft.channel.is_user() || draft.scope.as_str() != \"shared\" {", "if draft.scope.as_str() != \"shared\" {", STATUS),
    ("a note that makes way for a session's status stays as an open one", "store/src/lib.rt",
     "heads = accept(heads.as_slice(), &head, replaces.as_slice(), now);", "heads = accept(with_open(heads.as_slice(), replaces.first().copied().unwrap_or(0)).as_slice(), &head, replaces.as_slice(), now);", STATUS),
    ("a project's keys belong to sessions, too", "store/src/lib.rt",
     "if draft.channel.is_user() || draft.scope.as_str() != \"shared\" {", "if draft.channel.is_user() {", STATUS),
    ("a session writes the status of every longer name", "store/src/lib.rt",
     "below.starts_with(\"/\")) {", "!below.is_empty()) {", STATUS),
    ("a session doesn't get its own status back", "store/src/lib.rt",
     "head.author != author && !head.trust.is_user()).map(", "head.author != author && head.trust.is_user()).map(", STATUS),
    ("whoever writes in an open status closes it", "store/src/lib.rt",
     "Post::Open => draft.open = true,", "Post::Open => {}", STATUS),
    ("a refused status holds up all notes that wait behind it", "store/src/damage.rt",
     "                        Err(Error::AnothersStatus(_)) => false,\n", "", STATUS),
    ("the user's yes at a session's status holds for a note that wasn't shown", "store/src/lib.rt",
     "find(|&id| !shown.iter().any(|note| note.head.id == *id))", "find(|&id| *id == 0)", STATUS),
    ("a session is told that its own note is the user's", "store/src/lib.rt",
     "&& speaks_for_user(heads.as_slice(), held, head.author) =>", "&& held != 0 =>", STATUS),
    ("a status that the user's note refuses holds up all notes that wait behind it", "store/src/damage.rt",
     "                        Err(Error::StatusHeld(_)) => false,\n", "", STATUS),
    ("setup throws away a hook of the user's that speaks of Moult in a comment", "setup/src/toml.rt",
     "calls_moult(value.filter(|value| !value.is_empty()).unwrap_or(String::from(line)).as_str())", "calls_moult(line) || value.is_some_and(|value| value.is_empty())", EDGES),
    ("setup says Done over a TOML file that nobody can read", "setup/src/toml.rt",
     "        if !is_read {\n            return true;", "        if !is_read && start.is_empty() {\n            return true;", EDGES),
    ("a bare word passes for a value in JSON", "setup/src/jsonc.rt",
     "if !is_word(text.get(at..end)?) {", "if text.get(at..end)?.is_empty() {", EDGES),
    ("a list at the top of a YAML file passes for names", "setup/src/yaml.rt",
     'if line.starts_with("-") && !line.starts_with("---") && !said ||', 'if line.starts_with("-") && line.starts_with("---") && !said ||', EDGES),
    ("the list of what is open for one name shows the others' too", "store/src/lib.rt",
     "&& (ask.to.is_empty() || self", "&& (!ask.to.is_empty() || self", GIVEN),
    ("status counts the questions to sessions as the user's", "cli/src/main.rt",
     "    for_user.to = String::from(USER);\n", "", GIVEN),
    ("a torn TOML file counts as set up", "setup/src/programs.rt",
     "        Entry::Toml(_) | Entry::TomlList { .. } => !toml::is_broken(text),",
     "        Entry::Toml(_) | Entry::TomlList { .. } => true,", EDGES),
    ("a torn YAML file counts as set up", "setup/src/programs.rt",
     "        Entry::Yaml { .. } => !yaml::is_broken(text),",
     "        Entry::Yaml { .. } => true,", EDGES),
    ("setup says that all is there in a torn YAML file", "setup/src/programs.rt",
     "                if yaml::is_broken(out.as_str()) {",
     "                if false {", EDGES),
    ("a string that stays open is no fault in TOML", "setup/src/toml.rt",
     "quotes.is_some_and(|quotes| quotes.len() == 1)",
     "quotes.is_some_and(|quotes| quotes.len() == 9)", EDGES),
    ("a bracket that stays open is no fault in TOML", "setup/src/toml.rt",
     "            return true;\n        }\n    }\n    open.is_value()\n}",
     "            return true;\n        }\n    }\n    false\n}", EDGES),
    ("bare words at the left are no fault in YAML", "setup/src/yaml.rt",
     "!is_mark && !said && line.starts_with(\"-\") || ![\"-\", \".\", \"%\", \"}\", \"]\"].iter().any(|sign| line.starts_with(*sign)) && !line.contains(\":\")",
     "!is_mark && !said && line.starts_with(\"-\")", EDGES),
    ("a list in brackets is taken for bare words", "setup/src/yaml.rt",
     "line.matches('[').count() != line.matches(']').count() ||",
     "", EDGES),
    ("--undo says that nothing is there in a file it can't read", "cli/src/setup.rt",
     "(undo, hides(text, want))",
     "(undo, hides(text, want).filter(|why| why.is_empty()))", EDGES),
    ("a disputed note stays before the one that disputes it", "store/src/lib.rt",
     "        let mut out = disputed_last(out, more, keeping);\n",
     "        let _ = disputed_last(Vec::new(), more, keeping);\n", DISPUTED),
    ("of three versions only the first change is looked at", "core/src/seek.rt",
     "    let steps = all.len().saturating_mul(2).saturating_add(1);",
     "    let steps: usize = 3;", DISPUTED),
    ("a note that quotes the user falls behind the one that disputes it", "core/src/seek.rt",
     " || quotes_user(&note.head) || (keeping.states", " || (keeping.states", DISPUTED),
    ("a repeated try is known only for the notes that were there at the first look", "store/src/retry.rt",
     "            self.upto = head.id;",
     "            self.upto = u64::MAX;", RETRY),
    ("a clock that is set back leaves the marks as they were", "store/src/retry.rt",
     "            *self = Marks::new();\n",
     "", [CASES, "a clock that is set back by 24 minutes: a repeated try is known again"]),
    ("with the old marks recent ones are taken out", "store/src/retry.rt",
     "if self.latest.saturating_sub(recorded) < KEPT {",
     "if self.latest.saturating_sub(recorded) < KEPT / 4 {",
     [CASES, "when the old marks are taken out, a repeated try of a recent note is still known"]),
    ("who opens the store reads only the newest mark", "store/src/retry.rt",
     "            if head.id <= self.upto {",
     "            if head.id <= self.upto || (self.upto == 0 && !new.is_empty()) {",
     [CASES, "a store that is opened again knows a repeated try of an older note, too"]),
    ("one refused note of a call takes the others with it", "mcp/src/lib.rt",
     "                if why != Error::Busy {\n                    return None;",
     "                if why == Error::Busy {\n                    return None;", TOGETHER),
    ("the notes of a call are written in several steps", "store/src/lib.rt",
     "        Ok(self.keep(drafts, None, None, &[], None, true, now)?.saved)",
     "        let mut out: Vec<Saved> = Vec::new();\n        for draft in drafts {\n            out.extend(self.keep(vec![draft], None, None, &[], None, true, now)?.saved);\n        }\n        Ok(out)", TOGETHER),
    ("a note is told of one that comes after it in the same call", "store/src/lib.rt",
     "note.head.id != id && !later.contains(&note.head.id) && is_current(&note.head) && note.gone == 0 && likeness",
     "note.head.id != id && is_current(&note.head) && note.gone == 0 && likeness", TOGETHER),
    ("two notes of a call that are the same are both stored", "mcp/src/lib.rt",
     "            if drafts.contains(&draft) {",
     "            if false {", TOGETHER),
    ("a session is warned of what its own call replaced", "mcp/src/lib.rt",
     "        notes.gave(self.marks().as_str(), given.as_slice());",
     "        notes.gave(self.marks().as_str(), ids.as_slice());", TOGETHER),
    ("a spoiled month of the archive stops every session", "store/src/retry.rt",
     "                    Err(_) if head.place == Place::Archived => None,\n",
     "", [CASES, "a spoiled month of the archive keeps nobody from storing"]),
    ("a note that was stored before is judged without what its call changed", "store/src/lib.rt",
     "                    Some(earlier) if several =>",
     "                    Some(earlier) if several && earlier.id() == 0 =>", TOGETHER),
    ("a dispute counts for a repeated try after its note was withdrawn", "store/src/retry.rt",
     "} else if !disputes_of(state, heads, &head)?.is_empty() {",
     "} else if crate::int(id).is_some_and(|key| state.scan(crate::DISPUTES, rattle_store::key1(&key).as_slice(), 1).is_ok_and(|rows| rows.first().is_some_and(|row| crate::int_in(&row.fields, 0) == id))) {",
     [CASES, "a dispute by a note that was withdrawn doesn't count for a repeated try, as in the list"]),
    ("the list of disputed notes has those whose dispute is over", "store/src/lib.rt",
     "(disputed.contains(&head.id) && !disputes_of(self.store.state(), self.view.heads.as_slice(), head)?.is_empty())",
     "(disputed.contains(&head.id))", GIVEN),
    ("the list hides that a hook is missing", "cli/src/setup.rt", "} else if some {", "} else if some && !some {", EDGES),
    ("a search cuts first and looks for disputes afterwards", "store/src/lib.rt",
     "        let more = self.behind_the_limit(finder, ask, out.as_slice())?;",
     "        let more = self.behind_the_limit(finder, ask, &[])?;", DISPUTED),
    ("a hit of the user's is pushed back by a dispute between others", "core/src/seek.rt",
     "    note.head.trust.is_user() || quotes_user(&note.head) ||", "    quotes_user(&note.head) ||",
     (CORE, "with a limit of 2 the user's word keeps the second place, and the disputed note falls out")),
    ("one that disputes is brought in though it doesn't fit the search", "store/src/lib.rt",
     "            if fits {\n                out.add(head.id);",
     "            if fits || matches!(&which, Which::These(_)) {\n                out.add(head.id);", DISPUTED),
    ("a log comes before the state that it disputes", "core/src/seek.rt",
     " && new.head.kind != crate::Kind::Log && (at == 0", " && (at == 0",
     (CORE, "a log doesn't come before the state that it disputes")),
    ("what is gone from its file comes before what is there", "core/src/seek.rt",
     "        && (new.gone == 0 || old.gone != 0) && new.head", "        && new.head",
     (CORE, "one that is gone from its file doesn't come before one that is still there")),
    ("one whose time is over comes before the one it disputes", "core/src/seek.rt",
     " && (at == 0 || !is_expired(&new.body, at))", " && (at == 0 || at != 0)",
     (CORE, "one whose time is over doesn't come forward")),
    ("a state is pushed behind a log of the user's", "core/src/seek.rt",
     "quotes_user(&note.head) || (keeping.states && note.head.kind == crate::Kind::Status)",
     "quotes_user(&note.head) || (keeping.states && note.head.kind == crate::Kind::Log)",
     (CORE, "beside a log of the user's a disputed state stays where it was")),
    ("a search doesn't ask for a log of the user's", "store/src/lib.rt",
     "states: some && self.has_log_of_the_user(finder, ask) };", "states: !some && self.has_log_of_the_user(finder, ask) };", DISPUTED),
    ("only the hits are asked for a state, not what is brought in", "store/src/lib.rt",
     "out.iter().chain(more.iter()).any(|note| note.head.kind == Kind::Status)", "out.iter().any(|note| note.head.kind == Kind::Status)", DISPUTED),
    # What waits for the user.
    ("the view has questions whose own time is over or that are another session's", "store/src/waiting.rt",
     "    for note in all_of(notes, ask, &[Kind::Question], USER, false)? {",
     "    for note in all_of(notes, ask, &[Kind::Question], \"\", false)? {", WAITING),
    ("a promise to another session stands in the view before its day", "store/src/waiting.rt",
     "    is_expired(&note.body, now) || (!has_day && (note.to.is_empty() || note.to.as_str() == USER))",
     "    is_expired(&note.body, now) || !has_day", WAITING),
    ("what a session wrote down as the user's words doesn't wait for them", "store/src/waiting.rt",
     "        if note.head.trust == Trust::Reported && note.head.origin == Origin::Written",
     "        if note.head.trust == Trust::User && note.head.origin == Origin::Written", WAITING),
    ("anybody closes what was put to the user", "cli/src/main.rt",
     "                Consent::NobodyThere => return Err(failed(Error::Denied(Why::NotYours(other)))),",
     "                Consent::NobodyThere => notes.change_shown(act, Trust::User, USER, &note, now()).map_err(failed)?,", WAITING),
    ("a session is told of the questions of other projects", "cli/src/main.rt",
     "    let found = moult_store::waiting::waiting(&notes, &ask).map_err(failed)?;\n    if is_json {",
     "    ask.scopes = Vec::new();\n    let found = moult_store::waiting::waiting(&notes, &ask).map_err(failed)?;\n    if is_json {", WAITING),
    ("the line at the start takes the room of the user's rules", "store/src/hooks.rt",
     "    if out.len().saturating_add(waits.len()) <= HOOK_BUDGET {\n        out.push_str(waits.as_str());",
     "    if out.len() <= HOOK_CAP {\n        out.push_str(waits.as_str());",
     [CASES, "the user's rules take their room first, whatever a session has open"]),
    # Checks after a step.
    ("a session gives a rule a check", "core/src/after.rt",
     "            Kind::Rule => draft.channel.is_user(),\n            _ => false,\n        },\n    }\n}\n\n/// A check that holds.",
     "            Kind::Rule => true,\n            _ => false,\n        },\n    }\n}\n\n/// A check that holds.", [PROOF, "after-may_have_check"]),
    ("what stands in a text counts as run", "core/src/after.rt",
     "                    for words in split_words(without_texts(text.as_str()).as_str()) {",
     "                    for words in split_words(text.as_str()) {", CHECKS),
    ("a word between a program and its command doesn't matter", "core/src/after.rt",
     "                if plain == 0 {\n                    return None;\n                }\n", "", CHECKS),
    ("a command that failed counts as done", "core/src/after.rt",
     "            out.push(if step.end == End::Ran { Turn::Needed } else { Turn::Failed });",
     "            out.push(Turn::Needed);", CHECKS),
    ("a step that was never let run is reported", "core/src/after.rt",
     "        return if error.starts_with(\"Exit code \")", "        return if !error.is_empty()", CHECKS),
    ("the user's yes to a guard is forgotten after the step", "store/src/checks.rt",
     "                if !was_asked(dir, one.id(), step.id.as_str(), now) {", "                if now != 0 {", CHECKS),
    ("a yes to one call counts for every call", "store/src/guards.rt",
     "            Some(mark) if !wanted.is_empty() => *mark == wanted.as_str(),\n", "", CHECKS),
    ("one run of the tests is enough for every later push", "store/src/checks.rt",
     "                out.again = true;\n                return out;\n", "                out.again = true;\n", CHECKS),
    ("a subagent's steps count for nobody", "core/src/after.rt",
     "text_of(&json, &[\"parent_session_id\", \"session_id\"])", "text_of(&json, &[\"session_id\"])", CHECKS),
    ("a report takes up a line for every time", "store/src/checks.rt",
     "            one.times = one.times.saturating_add(1);", "            one.times = 1;", CHECKS),
    ("a test that failed isn't named", "store/src/checks.rt",
     "has_mark(line.what.as_str(), \"failed\") { 1 }", "has_mark(line.what.as_str(), \"failed\") { 0 }", CHECKS),
    ("the command itself is kept beside the store", "store/src/checks.rt",
     "    let (tool, name) = (plain(step.call.tool.as_str()), plain(session));",
     "    let (tool, name) = (plain(step.commands.concat().concat().as_str()), plain(session));", CHECKS),
    ("the files beside the store are open to others", "store/src/checks.rt",
     ".truncate(!more).mode(0o600)", ".truncate(!more).mode(0o644)", CHECKS),
    ("the first look at the rules may take for ever", "store/src/checks.rt",
     "    let has = within(FIRST_MILLIS, move || has_checks(of_store.as_str()));", "    let has = Some(has_checks(of_store.as_str()));", CHECKS),
    ("a look that was cut short leaves no trace", "store/src/checks.rt",
     "    if done == Some(true) {", "    if done != None {", CHECKS),
    ("a report of the second in which the user looks is lost", "store/src/checks.rt",
     "looked.get(&line.id).is_some_and(|at| line.at < *at)", "looked.get(&line.id).is_some_and(|at| line.at <= *at)", CHECKS),
    ("an agent takes a report out of the view", "cli/src/check.rt",
     "        Consent::NobodyThere => return Err(Stop::Failed(String::from(\"only the user at a terminal can say that they have looked\"))),",
     "        Consent::NobodyThere => {}", CHECKS),
    ("the hook after a step is there without a check", "cli/src/setup.rt",
     "== Some(true) { with_checks(plan, call) } else { plan }", "!= None { with_checks(plan, call) } else { plan }", CHECKS),
    ("an export leaves the check out", "core/src/page.rt",
     "                m.put(\"check\", Json::Object(inside));\n", "", [CASES, "an export has the check, and an import gives it back"]),
    ("a purged word stays in a check", "core/src/record.rt",
     "        out.check = None;\n", "", [CASES, "a purge of one of its words takes the check away"]),
    ("a name that a session chose stands outside the frame", "store/src/waiting.rt",
     "    for note in part.notes.iter().take(most) {\n        out.push_str(scoped_line(note, now).as_str());\n",
     "    for note in part.notes.iter().take(most) {\n        out.push_str(scoped_line(note, now).as_str());\n        out.push_str(note.scope.as_str());\n", WAITING),
    ("a program isn't told that a name poses as the user's", "store/src/waiting.rt",
     "string(named(who).as_str())", "string(who)", WAITING),
    ("a program isn't told of a refusal", "store/src/waiting.rt",
     "Json::Bool(line.denied())", "Json::Bool(false)", WAITING),
    ("a question whose time is over still waits", "store/src/waiting.rt",
     "        if !is_expired(&note.body, now) && seen.insert(note.head.id) {\n            questions.push(note);",
     "        if seen.insert(note.head.id) {\n            questions.push(note);", WAITING),
    ("a disputed note whose time is over still waits", "store/src/waiting.rt",
     "        if !is_expired(&note.body, now) && seen.insert(note.head.id) {\n            disputed.push(note);",
     "        if seen.insert(note.head.id) {\n            disputed.push(note);", WAITING),
    ("the line at the start counts what is the session's own", "store/src/waiting.rt",
     "    near.scopes.retain(|scope| !scope.starts_with(\"session:\"));\n", "", WAITING),
    ("the view has a project's old name", "store/src/projects.rt",
     "map_or(root, |p| p.name.as_str()))", "map_or(root, |_| root))", WAITING),
    ("whatever was removed counts for the folder that the step went to", "core/src/guard.rt",
     "call.paths.iter().any(|named| named.taken && named.low", "call.paths.iter().any(|named| named.sure && named.low", CHECKS),
    ("a bare name of a file that is gone isn't seen", "core/src/guard.rt",
     "        return (named(1), true);\n", "        return (Vec::new(), true);\n", CHECKS),
    ("a step that failed uses up what ran before it", "store/src/checks.rt",
     "            } else if !vain && !like {", "            } else if !like {", CHECKS),
    ("a step that only looked like it uses up what ran before it", "store/src/checks.rt",
     "            } else if !vain && !like {", "            } else if !vain {", CHECKS),
    ("tests that may have run are forgotten", "core/src/after.rt",
     "            out.push(Turn::Unclear);\n", "", CHECKS),
    ("the view doesn't say that it means since the last push", "store/src/checks.rt",
     "            one.again = one.again || has_mark(line.what.as_str(), \"again\");\n", "", CHECKS),
    ("of several commands that failed together each counts as run", "core/src/after.rt",
     "    if !guard.is_fit() || nobody_knows(step) {", "    if !guard.is_fit() || step.end == End::Unknown {", CHECKS),
    ("what was seen goes when the rule gets a new number", "store/src/waiting.rt",
     "now_at(notes, report.id).and_then(", "Some(report.id).and_then(", CHECKS),
    ("what ran is forgotten when the rule gets a new number", "cli/src/main.rt",
     "            moult_store::checks::renumbered(&notes, old, saved.id, time);\n", "            let _ = old;\n", CHECKS),
    ("a guarded step and an untested one are one report", "store/src/checks.rt",
     "let (guarded, like) = (line.what.starts_with(\"guarded\"),", "let (guarded, like) = (false && line.what.starts_with(\"guarded\"),", CHECKS),
    ("a session's file stays for ever once something was seen", "store/src/checks.rt",
     "!lines.iter().any(|line| is_open(line, &looked))", "!lines.iter().any(|line| is_told(line.what.as_str()))", CHECKS),
    ("a file goes although the user hasn't looked", "store/src/checks.rt",
     "        if is_old && !lines.iter().any(|line| is_open(line, &looked)) {", "        if is_old && !lines.is_empty() {", CHECKS),
    ("two hooks at the same moment lose a yes", "store/src/guards.rt",
     "fs::OpenOptions::new().create(true).append(true).mode(0o600).open(path.as_str()) {\n        let _ = file.write_all(out.as_bytes());",
     "fs::OpenOptions::new().create(true).write(true).truncate(true).mode(0o600).open(path.as_str()) {\n        let _ = file.write_all(out.as_bytes());", CHECKS),
    ("a folder that is open to others stays open", "store/src/checks.rt",
     "about.is_dir() && about.mode() & 0o077 != 0", "about.is_dir() && about.mode() == 0", CHECKS),
    ("nobody is told that others may read what the checks saw", "cli/src/main.rt",
     ", (moult_store::checks::folder(dir), \"WHAT CHECKS SAW\")", "", CHECKS),
    ("a second check ends the first one without a word", "cli/src/check.rt",
     "        check.guarded = check.guarded || had.guarded;\n        if check.before.is_empty() {", "        if had.guarded && had.before.is_empty() {", CHECKS),
    ("nobody says that the hook stays after the last check", "cli/src/check.rt",
     "    if has_checks(dir) == Some(false) {", "    if has_checks(dir) == None {", CHECKS),
    ("the hook after a step stays in the settings after the last check", "cli/src/setup.rt",
     "|plan| only_checks(with_checks(plan, call)))", "|_| Vec::new())", CHECKS),
    ("of a very long file the oldest lines count", "store/src/checks.rt",
     "SeekFrom::Start(size.saturating_sub(MOST))", "SeekFrom::Start(0)", CHECKS),
    ("a guard's log that changes its file counts twice", "store/src/guards.rt",
     "    if !out.starts_with(newer.as_str()) {", "    if !newer.is_empty() {", CHECKS),
    ("an empty file takes back all notes that came from it", "cli/src/main.rt",
     "    if text.as_str().trim_start_matches('\\u{feff}').trim().is_empty() {", "    if false {", EDGES),
    ("what a session wrote goes into the page as it is", "core/src/sheet.rt",
     "            '<' => out.push_str(\"&lt;\"),\n", "", PAGE),
    ("the page shows a sign for an entity that a session wrote", "core/src/sheet.rt",
     "            '&' => out.push_str(\"&amp;\"),\n", "", PAGE),
    ("the page shows hidden characters as they are", "core/src/sheet.rt",
     "    escaped(out, safe(given, true).as_str());", "    escaped(out, given);", PAGE),
    ("the page lets in every style", "core/src/sheet.rt",
     "    raw(&mut out, STYLE_SUM);\n", "    raw(&mut out, \"unsafe-inline\");\n", PAGE),
    ("others can read the page", "store/src/paged.rt",
     "create_new(true).mode(0o600)", "create_new(true).mode(0o644)", PAGE),
    ("the folder of the page stays open to others", "store/src/paged.rt",
     "    if about.mode() & 0o077 != 0 {", "    if false {", PAGE),
    ("the page goes through a link", "store/src/paged.rt",
     "    if !about.is_dir() {", "    if false {", PAGE),
    ("the pages before stay", "store/src/paged.rt",
     ".and_then(|_| sweep(folder.as_str(), name.as_str()))", "", PAGE),
    ("a purge leaves the page", "store/src/lib.rt",
     "    let paged = paged::remove(dir);\n", "    let paged: Result<(), Error> = Ok(());\n", PAGE),
    ("the page has each kind for itself, not the oldest first", "store/src/paged.rt",
     "    all.sort_by(|(_, a), (_, b)| (a.head.recorded, a.head.id).cmp(&(b.head.recorded, b.head.id)));\n", "", PAGE),
    ("the page calls a refusal a yes", "store/src/paged.rt",
     "if Line::of(note, now).denied() { \"a no\" }", "if false { \"a no\" }", PAGE),
    ("the address of the page begins where the person stands", "store/src/paged.rt",
     'return Ok(format!("{}/{}", whole, name));', "return Ok(path);", PAGE),
    ("the page has the notes from before a purge", "store/src/paged.rt",
     "    notes.refresh()?;\n", "", (CASES, "a page has no text that was purged after the store was opened")),
    ("the page gives an address where a purge took the file away", "store/src/paged.rt",
     "if fs::symlink_metadata(path.as_str()).is_ok() {", "if true {", PAGE),
    ("the notes are read before the page's file is there", "store/src/paged.rt",
     HELD_BEFORE, HELD_AFTER, PAGE),
    ("a store with a very long name can't finish a purge", "store/src/paged.rt",
     "io::ErrorKind::NotFound | io::ErrorKind::InvalidFilename)", "io::ErrorKind::NotFound)", PAGE),
    ("the page calls an old entry new", "core/src/sheet.rt",
     "    if age.ends_with('s') {", "    if !age.is_empty() {", (CORE, "after a minute the page says how old it is")),
    ("a rule that may not have been followed stands below the others", "store/src/paged.rt",
     "(!seen.contains_key(&a.head.id), a.head.id).cmp(&(!seen.contains_key(&b.head.id), b.head.id))", "b.head.id.cmp(&a.head.id)", CHECKS),
    ("a search waits for a busy store once more, to see if it is damaged", "mcp/src/lib.rt",
     "        if self.is_busy {\n            return Err(why);", "        if false {\n            return Err(why);", HOLDS),
    ("each note of a call waits for a busy store anew", "mcp/src/lib.rt",
     "            Err(why) if self.is_busy => return Some(", "            Err(why) if false => return Some(", HOLDS),
    ("a release file with more than its three files is taken", "update/src/lib.rt",
     "    if inside.len() != FILES.len() || ", "    if ", UPDATE),
    ("a link passes for a file of a release", "update/src/lib.rt",
     " && PLAIN.contains(&one.kind)", "", (CASES, "each file of a release is a plain one, the licence too")),
    ("the program may be for another system than its README says", "update/src/lib.rt",
     "    is_program(system, program) && has(", "    has(", UPDATE),
    ("the program may be of another version than its README says", "update/src/lib.rt",
     " && has(program, version.as_bytes())\n", "\n", UPDATE),
    ("versions are compared by letter", "cli/src/update.rt",
     "    if numbers(release.version.as_str()) <= numbers(VERSION) {", "    if numbers(release.version.as_str()) == numbers(VERSION) {", UPDATE),
    ("Moult for another system is put in place", "cli/src/update.rt",
     "    if release.system.as_str() != system() {", "    if false {", UPDATE),
    ("an update in Homebrew's folder", "cli/src/update.rt",
     '    if path.contains("/Cellar/") {', "    if false {", UPDATE),
    ("who wants to change a note by update is told about files", "cli/src/update.rt",
     "    if given.first().is_some_and(|first| is_id(first.as_str())) {", "    if false {", TERMINAL),
    ("an update without the person's code", "cli/src/update.rt",
     """        Consent::Refused => Err(nothing_done("the code wasn't typed")),""", "        Consent::Refused => Ok(()),", UPDATE),
    ("two updates at once", "cli/src/update.rt",
     """        Err(TryLockError::WouldBlock) => return Err(nothing_done("another `moult update` is running")),""", "        Err(TryLockError::WouldBlock) => {}", UPDATE),
    ("an update that was overtaken keeps the new program as the old one", "cli/src/update.rt",
     "    match place() {\n", "    match Ok::<(String, String), Stop>((String::from(at), String::from(name))) {\n", UPDATE),
    ("a download that failed ends as if all were well", "cli/src/update.rt",
     "    let Some(packed) = incoming(&args)? else {", "    let Some(packed) = incoming(&args)?.filter(|all| !all.is_empty()) else {", UPDATE),
    ("a question that goes into a file counts as seen", "cli/src/terminal.rt",
     """    if !(io::stdout().is_terminal() || is_a_ttys("/dev/fd/1")) {""", "    if false {", UPDATE),
    ("the program before isn't kept", "cli/src/update.rt",
     """    keep_this(at, name).map_err(is_as_it_was)?;
    fs::rename(staged,""", "    fs::rename(staged,", UPDATE),
    ("an update that was stopped leads back to the wrong version", "cli/src/update.rt",
     " && version != VERSION && found.as_ref().is_none_or(|best| numbers(version) > numbers(best.as_str()))", " && found.as_ref().is_none_or(|best| numbers(version) < numbers(best.as_str()))", UPDATE),
    ("an update without a copy of the notes", "cli/src/update.rt",
     "    let copy = match &mut notes {", "    let mut nobody: Option<Notes> = None;\n    let copy = match &mut nobody {", UPDATE),
    ("a purge leaves the copy from before an update", "store/src/lib.rt",
     "    let kept = before::remove(dir);\n", "    let kept: Result<(), Error> = Ok(());\n", UPDATE),
    ("the copy's folder comes back after a purge", "store/src/lib.rt",
     """        std::env::set_current_dir(dir).map_err(|why| Error::Io(why.kind()))?;
        let done = self.store.copy_to(".", patience())""", """        let done = self.store.copy_to(dir, patience())""", [CASES, "a folder that was taken away isn't made again for the copy of an update"]),
    ("the copy of an update takes a folder of the user's", "store/src/before.rt",
     "    take(dir, to, false)?;\n", "    take(dir, to, true)?;\n", UPDATE),
    ("what a stopped purge leaves of the copy counts as somebody else's", "store/src/before.rt",
     "        match fs::rename(path, old.as_str()) {", "        match emptied(path).map_err(|_| io::Error::from(io::ErrorKind::Other)) {", UPDATE),
    ("undo leaves the hook after a step in settings of TOML", "setup/src/toml.rt",
     "\"compact\", \"tool\", \"after\"]", "\"compact\", \"tool\"]", CHECKS),
    ("a check of a guard stays when the guard's word is purged", "core/src/record.rt",
     "        out.check = without_guard(out.check.take());\n", "", [CASES, "a purge of a guard's word ends what looks after the guard, and nothing else"]),
    ("the value of an option counts as the next word", "core/src/after.rt",
     "                sure = sure && same && here == After::Word;", "                sure = sure && same;", [CASES, "a word that may be an option's value only looks like it"]),
    ("a shell anywhere in the line reads every text", "core/src/after.rt",
     "piped || shell_at(front.trim_end_matches('<'), true)", "piped || front.split_whitespace().any(|word| is_shell(word))", [CASES, "a shell earlier in the line doesn't read the text"]),
    ("a note replaced since the last search doesn't lead on", "store/src/lib.rt",
     "        if touched {\n            self.older = None;\n        }\n", "        let _ = touched;\n",
     [CASES, "then its words lead to the one in its place"]),
    ("a replaced note leads on though a hit has as many of the words", "store/src/lib.rt",
     "let enough = has > best && ", "let enough = ",
     [CASES, "nor one that finds as many of its words in a current note"]),
    ("another project's replaced note leads on", "store/src/lib.rt",
     "                && (ask.scopes.is_empty() || ask.scopes.iter().any(|one| one.as_str() == scope));\n            if here {", ";\n            if here {",
     [CASES, "another project isn't told of it, though the newer note is for all"]),
    ("a replaced note leads to any kind", "store/src/lib.rt",
     "|| self.view.among(ask, Which::These(&[last.id])).is_empty()", "",
     [CASES, "and only one of the kinds that were asked for"]),
    ("the file that another hook has just made goes before its line is in it", "store/src/checks.rt",
     "            None => fs::symlink_metadata(path.as_str()).ok().and_then(|about| u64::try_from(about.mtime()).ok()),", "            None => Some(0),", CHECKS),
]


def build(test=()):
    command = shlex.split(os.environ.get("BUILD", "bazel build --jobs=2"))
    target = INSIDE[test[0]][0] if test[:1] and test[0] in INSIDE else "//cli:moult"
    return subprocess.run([*command, target], capture_output=True, text=True)


def cases(kind):
    """Which of these inner cases fail, or None if they didn't come to their end."""
    try:
        result = subprocess.run([INSIDE[kind][1]], capture_output=True, text=True, errors="replace", timeout=600, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None
    lines = result.stdout.splitlines()
    red = [line[5:] for line in lines if line.startswith("FAIL ")]
    if result.returncode == 0 and not red and any(line.startswith("PASS: ") for line in lines):
        return []
    if result.returncode == 1 and red and any(line.startswith(f"FAILED: {len(red)} cases") for line in lines):
        return red
    return None


def fails(test):
    """What the suite says if it fails, and nothing if it passes."""
    try:
        result = subprocess.run([*test, BINARY], capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "it didn't end within ten minutes"
    # Which checks failed, where a suite says so, comes last.
    lines = (result.stdout + result.stderr).splitlines()
    lines += [line for line in lines if line.startswith("FAIL ")][:5]
    return "\n".join(lines)[-3000:] or "it failed without a word" if result.returncode else ""


def misfits():
    """Faults whose text isn't in the source exactly once any more: a rebuild of the
    code would switch them off without a word."""
    return [f"{number}: {label}: {Path(filename).read_text().count(old)} times in {filename}"
            for number, (label, filename, old, new, _) in enumerate(MUTATIONS, 1)
            if Path(filename).read_text().count(old) != 1 or old == new] + unknown(MUTATIONS)


def unknown(mutations):
    """Faults whose suite, or whose inner case, isn't there."""
    source = {kind: "".join(path.read_text() for path in sorted(Path(folder).glob("*.rt"))) for kind, (_, _, folder) in INSIDE.items()}
    out = []
    for number, (label, _, _, _, test) in enumerate(mutations, 1):
        if test[0] in INSIDE:
            fine = len(test) == 2 and source[test[0]].count(f'"{test[1]}"') == 1
        elif test[0] == PROOF:
            fine = len(test) == 2
        else:
            fine = len(test) == 2 and test[0] in ("python3", "bash") and Path(test[1]).is_file()
        if not fine:
            out.append(f"{number}: {label}: no such suite or case: {test}")
    return out


def older(filename):
    """The faults of another mutations.py."""
    spec = importlib.util.spec_from_file_location("older", filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.MUTATIONS, f"no faults in {filename}"
    return module.MUTATIONS


def chosen(words, before=None):
    everything = list(range(1, len(MUTATIONS) + 1))
    if words[:1] == ["--part"]:
        which, parts = map(int, words[1].split("/"))
        assert 1 <= which <= parts
        if words[2:]:
            how, filename = words[2:]
            assert how in ("--added", "--others")
            before = older(filename) if before is None else before
            everything = [n for n in everything if (MUTATIONS[n - 1] not in before) == (how == "--added")]
        return everything[which - 1::parts]
    return [int(word) for word in words] or everything


def room():
    """A suite that fails because the disk is full has caught nothing. None needs as much as this."""
    for folder in (".", tempfile.gettempdir()):
        free = shutil.disk_usage(folder).free // 10**9
        if free < LEAST_FREE_GB:
            raise SystemExit(f"The disk is nearly full: {free} GB free for {folder}, and {LEAST_FREE_GB} are wanted. No suite was asked.")


def main():
    wrong = misfits()
    if wrong:
        raise SystemExit("Faults that no longer fit the source:\n" + "\n".join(wrong))
    if sys.argv[1:] == ["--look"]:
        # The added ones and the others are all there are, each once, whatever was there before.
        for before in ([], MUTATIONS, MUTATIONS[:-5], MUTATIONS[3:]):
            parts = [chosen(["--part", f"{n}/9", how, ""], before) for n in range(1, 10) for how in ("--added", "--others")]
            assert sorted(sum(parts, [])) == chosen([]), "a fault is in no part, or in two"
        print(f"{len(MUTATIONS)} faults fit the source")
        return
    numbers = chosen(sys.argv[1:])
    if not numbers and "--added" in sys.argv:
        print("no fault of this part is new")
        return
    assert numbers, "nothing to do"
    built = build()
    if built.returncode:
        raise SystemExit(f"The program doesn't build without a fault either:\n{built.stdout}{built.stderr}")
    suites = {tuple(MUTATIONS[number - 1][4]) for number in numbers}
    for kind in sorted({test[0] for test in suites if test[0] in INSIDE}):
        built = build((kind,))
        if built.returncode:
            raise SystemExit(f"The inner cases of {INSIDE[kind][2]} don't build without a fault either:\n{built.stdout}{built.stderr}")
        room()
        red = cases(kind)
        if red is None or red:
            raise SystemExit(f"The inner cases of {INSIDE[kind][2]} fail without any fault: {red}")
        print(f"the inner cases of {INSIDE[kind][2]} pass without a fault", flush=True)
    for test in suites:
        if test[0] == PROOF or test[0] in INSIDE:
            continue
        said = fails(test)
        if said:
            raise SystemExit(f"{test[-1]} fails without any fault:\n{said}")
        print(f"{test[-1]} passes without a fault", flush=True)
    failed = []
    for number in numbers:
        label, filename, old, new, test = MUTATIONS[number - 1]
        path = Path(filename)
        intact = path.read_bytes()
        try:
            path.write_text(intact.decode().replace(old, new))
            built = build(tuple(test))
            if test[0] == PROOF:
                # No other fault of the build counts, and neither does a program.
                refusal = f"error: `{test[1]}` has goals that its tactic doesn't prove"
                if built.returncode and refusal in built.stdout + built.stderr:
                    print(f"{number}: CAUGHT by the proof {test[1]} ({label})", flush=True)
                    continue
            if built.returncode:
                print(f"{number}: BUILD FAILED ({label})\n{built.stdout}{built.stderr}", flush=True)
                failed.append(number)
                continue
            room()
            if test[0] in INSIDE:
                red = cases(test[0])
                if red is not None and test[1] in red:
                    print(f"{number}: CAUGHT by the inner case \"{test[1]}\" ({label}); {len(red)} failed in all", flush=True)
                else:
                    how = "they didn't come to their end" if red is None else f"others failed: {red[:3]}" if red else "all passed"
                    print(f"{number}: SURVIVED ({label}): the inner case \"{test[1]}\" didn't fail, {how}", flush=True)
                    failed.append(number)
                continue
            said = "" if test[0] == PROOF else fails(test)
            if said:
                lines = said.strip().splitlines()
                named = [line for line in lines if line.startswith("FAIL ")]
                why = "; ".join(dict.fromkeys(named)) or lines[-1]
                print(f"{number}: CAUGHT by {test[-1]} ({label}): {why[:400]}", flush=True)
            else:
                print(f"{number}: SURVIVED ({label})", flush=True)
                failed.append(number)
        finally:
            path.write_bytes(intact)
    print(f"{len(numbers) - len(failed)} of {len(numbers)} faults caught")
    if failed:
        raise SystemExit(f"Not caught: {failed}\nEither the suite has a gap, or another check in the source "
                         "does the same, and then this fault can't be caught by itself.")


if __name__ == "__main__":
    main()
