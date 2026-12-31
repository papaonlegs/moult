# Suggested notes

An agent can offer you a note to keep. **This is off until you turn it on**, also after an
update. `moult setup` asks once when it makes a new store at a terminal; anything but the
code leaves it off.

```sh
moult suggestions         # is it on, and how many matters were skipped
moult suggestions on      # asks you for a code
moult suggestions off     # at once
moult suggestions clear   # forgets what was offered and skipped; asks you for a code
```

Sessions that start after that have a seventh tool, `moult_suggest`. After an important
decision or a repaired bug, an agent may end its answer with one line:

> Keep a note for later sessions? "The mill's ledger goes by lunar months." (keep, change or skip)

**Whether a model offers anything is up to the model.** Moult can't make it ask, and can't
keep it from writing such a line without asking Moult first. The limits below hold for
agents that ask.

## How often

The agent asks Moult first, and Moult says no

- when three were offered in this session within 24 hours, or six in this project;
- when the same was offered in this project within the last 90 days, whatever became of it;
- when you skipped this matter, in any session of the project;
- when 2,000 are written down. None of them falls out to make room;
- when anything is wrong with its file. It never asks to be on the safe side.

So the same doesn't come **again within 90 days, and never after a skip**. The skips hold
until you clear them at a terminal, with `moult suggestions clear`.

**Moult knows of a skip only if the agent passes it on.** Not every model does. Then the
offer counts as not answered, and the same can come again after 90 days.

What is the same goes by words: a matter said in quite other words can come again, and one
that shares many words with another can be kept back.

## What becomes of your answer

- **keep** or **change**: the agent stores the wording as a note of its session. It isn't
  your own word: that takes `moult confirm ID` and the code, as with any note. It never
  becomes a rule, a permission or a guard of yours by being kept.
- **skip**, or no answer: the agent is told to store nothing.

**A note that an agent stores is its own report, whether it asked you or not.** An agent can
store notes without this, and some do so without waiting for your answer. Only what is
marked `user` is yours.

The text of an offer isn't stored. For each one the file `suggested` in the store's folder
keeps the time, the session, the project and marks of its words. The marks can't be read
back, but **whoever has the folder can test a guess against them**, as with the notes
themselves. The filter for passwords goes over the text before it is shown. Marks go after
90 days, those of skipped matters when you clear them. The file stays under 2 MB.

## Where it works

In programs that take Moult's tools, also over SSH and HTTP. Not for an agent that has
only the shell or the skill. A session that was running when you turned it on gets the
tool with its next start; after you turn it off, the tool answers no at once.

A backup and an export take the file along. **A restore never turns it on**: it is on
after one only if it was on here before. Moult 0.6.5 and older leave the file alone and
offer nothing.
