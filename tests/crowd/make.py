"""Create a synthetic Moult export and its answer key using only the stdlib."""

import argparse
from datetime import date, datetime, time, timezone
from hashlib import sha256
import json
from pathlib import Path
import random

SIZES = (300, 1500, 5000)
PROJECTS = ("vellum-lathe", "sedge-spindle", "tallow-loom")
SESSIONS = (("wren-ivory", "linnet-russet"), ("tern-mauve", "pipit-umber"),
            ("rail-saffron", "rook-pewter"))
COMPONENTS = (
    "ingest normalizer thumbnailer renderer packer sampler reconciler"
    " formatter scheduler scanner compiler replicator exporter consolidator"
    " validator assembler comparator scrubber annotator rasterizer"
).split()
MACHINES = ("flint flintlet shale shalet chalk chalklet marl marlet"
            " chert chertlet pumice pumicet basalt basaltet").split()
MEASURES = (
    ("retry interval", "pause between attempts", "seconds", 2, 45),
    ("retention window", "how long copies stay around", "days", 5, 90),
    ("batch ceiling", "largest bundle we accept", "items", 25, 350),
    ("drain timeout", "wait for work to finish", "seconds", 10, 120),
    ("sampling cadence", "how often we take a reading", "minutes", 2, 60),
    ("buffer capacity", "room for pending work", "entries", 50, 800),
    ("rotation interval", "how often we swap files", "hours", 2, 36),
    ("flush threshold", "how much accumulates before writing", "blocks", 4, 48),
)
TEMPLATES = (
    "The {measure} for {subject} is {value} after the rehearsal.",
    "{subject} now uses {value} as its {measure}. The dry run is complete.",
    "Set the {measure} to {value} on {subject} before the next handoff.",
    "The signed-off setting on {subject} is {value} for the {measure}.",
    "Use {value} for the {measure} when bringing up {subject}.",
    "The runbook entry for {subject} sets the {measure} at {value}.",
    "The operator read back {value} for the {measure} on {subject}.",
    "Keep the {measure} at {value} on {subject} for this rollout.",
)
DETAILS = (
    "The replay finished with the spool empty.",
    "A second operator verified the change against the maintenance worksheet.",
    "The overnight trace showed a quiet queue after the switchover.",
    "Leave a copy of the worksheet beside the rehearsal checklist.",
    "The first pass had noisy readings while the cache filled.",
    "The follow-up run used the same fixture with a colder cache.",
    "The review focused on the restart path and the final checkpoint.",
    "The monitor took another reading after the workers settled.",
    "The previous trial used a separate fixture with fewer workers.",
    "No additional adjustments were needed during the handoff.",
    "The comparison uses the last complete rehearsal as its reference.",
    "The release checklist records which operator observed the restart.",
)


def export_comment(name, fields):
    payload = json.dumps(fields, ensure_ascii=True, separators=(",", ":"))
    payload = payload.replace("--", r"-\u002d")
    return f"<!-- {name} {payload} -->\n"


def generate(size, end, seed):
    rng = random.Random(seed)
    notes = []
    questions = []

    def note(kind, author, scope, day, gist, body, **fields):
        if len(gist) > 120:
            gist = gist[:120].rsplit(" ", 1)[0]
        row = dict(kind=kind, author=author, scope=scope, place="here",
                   recorded=end - day * 86400, gist=gist, trust="agent")
        row.update(fields)
        notes.append((row, body))
        return row

    for i in range(12):
        project = PROJECTS[i % 3]
        owner = SESSIONS[i % 3][(i // 3) % 2]
        instruction = (
            f"Before moving {project} fixtures to {MACHINES[i]}, save the rehearsal "
            "worksheet with the rollback steps and ask the operator to review it."
        )
        if i < 6:
            note("rule" if i % 2 == 0 else "permission", "user",
                 "project:" + project, 541 - i, instruction, instruction,
                 trust="user", spoken=True, quote=instruction)
        else:
            kind = ("promise", "question", "rule")[i // 2 % 3]
            fields = {"trust": "reported"} if kind == "rule" else {"to": owner}
            body = rng.choice(DETAILS)
            if kind == "promise":
                body = f"I will reconcile the rehearsal worksheet for {project} after the handoff."
            if kind == "question":
                body = f"Who should review the empty-spool trace for {project}?"
            note(kind, owner, "project:" + project, 30 - i, body, body, **fields)

    subjects = [(project, component, machine, env, measure)
                for project in range(3) for component in COMPONENTS
                for machine in MACHINES for env in ("staging", "production")
                for measure in range(len(MEASURES))]
    rng.shuffle(subjects)
    # Keep separate topics across folds, with ten queries per phrasing in
    # the exam and twenty per phrasing in tuning.
    labels = [(split, phrasing) for split, count in (("tune", 20), ("exam", 10))
              for phrasing in ("words", "reworded") for _ in range(count)]
    rng.shuffle(labels)
    for i, (p, component, machine, env, measure_index) in enumerate(
            subjects[: (size - len(notes)) // 3]):
        project = PROJECTS[p]
        scope = "project:" + project
        author, peer = SESSIONS[p][::(-1 if i % 2 else 1)]
        measure, paraphrase, unit, low, high = MEASURES[measure_index]
        before, after = rng.sample(range(low, high), 2)
        subject = f"the {env} {component} on {machine}"
        old_day = rng.randint(200, 539)
        new_day = rng.randint(0, 170)
        kind = ("status", "fact", "decision", "pointer")[i % 4]
        keyed = i % 8 < 4
        fields = {"key": f"{project}/{env}/{machine}/{component}/{measure_index}"} if keyed else {}
        source = f"runbooks/{project}/{component}.md:{20 + measure_index}"

        def setting(who, day, value, is_latest, words, target, **extra):
            gist = rng.choice(TEMPLATES).format(
                subject=target, measure=words, value=f"{value} {unit}")
            details = " ".join(rng.sample(DETAILS, rng.randint(1, 4)))
            change = ""
            if is_latest:
                change = f" The earlier setting of {before} {unit} no longer applies."
            return note(kind, who, scope, day, gist, f"{gist}{change}\n\n{details}",
                        source=source, **extra)

        old = setting(author, old_day, before, False, measure, subject, **fields)
        current = setting(author if keyed else peer, new_day, after, True,
                          measure, subject, **fields)
        if keyed:
            old["replacement"] = current
            current["previous"] = old

        outdated = [old]
        if i % 3 == 0:
            other_env = "production" if env == "staging" else "staging"
            setting(peer, rng.randint(0, 190), before, False, measure,
                    f"the {other_env} {component} on {machine}")
        elif i % 3 == 1:
            other_machine = MACHINES[MACHINES.index(machine) ^ 1]
            setting(peer, rng.randint(0, 190), before, False, measure,
                    f"the {env} {component} on {other_machine}")
        else:
            # Record the old value in the terminology of the rehearsal itself.
            gist = (f"We rehearsed {subject} with {before} {unit} for "
                    f"{paraphrase} while checking the restart path.")
            outdated.append(note("log", peer, scope, (old_day + new_day) // 2,
                                 gist, f"{gist}\n\n{rng.choice(DETAILS)}", source=source))
        if i < len(labels):
            split, phrasing = labels[i]
            words = measure if phrasing == "words" else paraphrase
            query = f"{words} {project} {env} {component} {machine}"
            questions.append(dict(split=split, phrasing=phrasing, project=project,
                                  session=peer, query=query, current=current,
                                  outdated=outdated, linked=keyed))

    while len(notes) < size:
        i = len(notes) % 3
        body = rng.choice(DETAILS)
        note("summary", SESSIONS[i][0], "project:" + PROJECTS[i],
             rng.randint(0, 541), body, body)
    notes.sort(key=lambda entry: entry[0]["recorded"])
    for i, (fields, _) in enumerate(notes, 1):
        fields["id"] = i
    for fields, _ in notes:
        if "replacement" in fields:
            replacement = fields.pop("replacement")
            fields.update(replaced_by=replacement["id"], replaced_at=replacement["recorded"])
        if "previous" in fields:
            fields["replaces"] = [fields.pop("previous")["id"]]
    for question in questions:
        question["current"] = question["current"]["id"]
        question["outdated"] = [row["id"] for row in question["outdated"]]
    return notes, questions


def write_export(folder, notes, end):
    folder.mkdir()
    records = []
    for fields, body in notes:
        date_text = datetime.fromtimestamp(fields["recorded"], timezone.utc).date()
        records.append(f"## #{fields['id']} {fields['kind']}, {date_text}\n\n"
                       f"{export_comment('moult', fields)}\n"
                       f"```text\n{body}\n```\n\n")
    pages = ["".join(records[i:i + 1000]) for i in range(0, len(records), 1000)]
    export = sha256("".join(pages).encode()).hexdigest()[:16]
    cover = dict(format=1, notes=len(notes), last_id=len(notes), last=end,
                 salt="00" * 32, export=export)
    (folder / "about.md").write_text("# Synthetic Moult export\n\n"
                                     + export_comment("moult-export", cover), encoding="utf-8")
    for i, page in enumerate(pages, 1):
        (folder / f"notes-{i:06d}.md").write_text(
            f"## # page {i} of export {export}\n\n{page}", encoding="utf-8")


def make(folder, size, day, seed):
    end = int(datetime.combine(day, time.min, timezone.utc).timestamp())
    notes, questions = generate(size, end, seed)
    write_export(folder, notes, end)
    return questions


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("size", type=int, choices=SIZES)
    parser.add_argument("export", type=Path, help="a new export directory")
    parser.add_argument("--day", type=date.fromisoformat, default=datetime.now(timezone.utc).date())
    parser.add_argument("--seed", type=int, default=43171)
    args = parser.parse_args()
    key = make(args.export, args.size, args.day, args.seed)
    (args.export / "questions.json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
