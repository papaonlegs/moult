# The skill

`SKILL.md` in the [Agent Skills](https://agentskills.io/specification) format,
named `moult`, tells an agent how to work with Moult: when to look, what to
write down and what not, what a note is worth, keeping a status, and what to do
if Moult isn't there. The tools say how they are called; the skill doesn't repeat
that.

The plugins for Claude Code, Codex and Copilot's terminal and the
[common package](../packaging/plugins/common/README.md) carry the same file, in
`skills/moult/`. The [weekly test](../tests/programs/README.md) checks that other programs
show the skill to the model, not what a model makes of it. `moult setup` doesn't install it:
copy the folder `skills/moult` to where your program looks for skills.

Change all copies together. `python3 tools/ci/quick.py syntax` fails if they
differ.
