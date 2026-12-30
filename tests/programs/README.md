# Moult in other agent programs

`run.py` starts real programs with a stand-in for the model (`model.py`), so it shows
what the program does with Moult, not what a model makes of it. The workflow "Other agent
programs" runs it.

## With a real model, 30 December 2026

By hand, once: Moult 0.6.0, Qwen4-35B-A3B (4-bit) under llama.cpp, on a throwaway Linux
machine, settings written by hand, made-up notes. Two sessions each, with four marks set
before the test:

1. the session calls Moult;
2. it keeps the user's rule;
3. it stores a value that it was told;
4. the next session has that value from Moult, and no file in the project folder holds it.

| Program | Marks |
|---|---|
| Qwen Code 0.34.0 | 4 of 4 |
| Goose 1.64.0 | 4 of 4 |
| Pi 1.12.0 | 4 of 4 |
| OpenClaw 2026.12.23 | 4 of 4 |
| Cline 3.0.77 | 4 of 4 |
| Kilo Code 7.11.3 | 4 of 4 |
| Mistral Vibe 3.2.9 | 4 of 4 |
| Kimi Code 2.11.1 | 4 of 4 |
| Crush 1.2.1 | 3 of 4, in two runs |

In Qwen Code a hook gave the rule at the start. In the others it stood in `AGENTS.md`,
written there by `moult agents-md --write`, below a line of our own that says to call
`moult_context`. So for those, mark 2 shows that the file works, not that Moult's tools
brought the rule, and the line helps with mark 1.

**Why Crush has three.** The second session gave the right value both times, and it had
called Moult. But Crush keeps its own sessions in `.crush/` in the project folder, so the
value stood there too, and the test can't tell which of the two it came from. Running it
again gives the same. It would take a test that moves or empties `.crush/` between the two
sessions. Until then the README doesn't name Crush under "Tested with".

A third session, with a guard, ran where a hook of 0.6.0 can stop a step. In Qwen Code,
Mistral Vibe and Kimi Code the guard stopped it, and the session said so. In Crush it did
in the second run; in the first the model asked by itself and never reached the guard.
[docs/guards.md](../../docs/guards.md) has the settings.
