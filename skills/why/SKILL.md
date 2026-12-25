---
name: why
description: Find the real root cause of a problem that keeps coming back, fix it, and prove it stays fixed. Use when the same problem happens a second time, a fix did not hold, a tool keeps failing, or the user says "why does this keep happening", "root cause", "又來了", "為什麼一直", "找真因", "根本解".
---

# Find the real cause / 找真因

The goal is not an explanation. It is "this does not happen again". Without proof, say "changed, still watching", never "fixed".
目標不是解釋，是不再發生。沒證明之前只能說「改好了，還在觀察」。

## Steps
1. **State the problem** in the user's own words: first time, latest time, how often, when it does *not* happen. If your count disagrees with the user's, assume your search is wrong first.
2. **Look up earlier attempts.** Why did the last fix not hold? That is a clue.
3. **Check the ruler.** "0 results" may mean "never happened", "logs were already deleted" or "no permission to look". Find the oldest record you can see before trusting a zero.
4. **Find a control.** Same moment, same kind of thing, but healthy: what is the only difference (version, settings, permissions, how it was started, other programs)?
5. **Keep asking why** until the answer names a file, a setting or a measured limit. "High load", "bad luck" and "the AI forgot" are not causes. There may be more than one.
6. **Make it happen on purpose.** If you cannot, call it a guess and say which date and which record will settle it.
7. **Fix only that cause**, after a backup, then rerun the exact thing that failed. Report before/after numbers from the same ruler, and any side effects.
8. **Register it**, so a program keeps checking instead of your memory:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/bin/why.py" add "browser tabs freeze" \
     --cause "hidden tabs get the lowest CPU priority" --evidence "browser started with the flag: fine; without: 12 stuck" \
     --count "ps -axo pri=,command= | awk '/type=renderer/ && !/awk/ && \$1<=4{n++} END{print n+0}'" \
     --proof "ps -axo command= | awk '/type=renderer/ && !/awk/{n++} END{print n+0}'" \
     --until 2027-01-01 --fixer "this session"
   ```
   - `--count` prints how many times it came back (`$SINCE` = when registered). `--proof` uses the same ruler on something that must exist.
   - Run it only with commands you wrote and understand: they are executed every hour.

## Put it on the board (once)
Add this light with the `add-light` skill. It measures once an hour and turns red when something needs you:
```json
{"name": "Fixes still holding", "check": {"type": "script", "cmd": "python3 /ABSOLUTE/PATH/TO/bg-lights/bin/why.py light"}}
```

## When that light is red
| State | Do |
|---|---|
| `back` | The cause was wrong or incomplete. Start again at step 1, write down why it was wrong, then `add` again (history is kept). It never turns green by itself. |
| `cannot-measure` | Fix the ruler. Never treat it as zero. |
| `needs-review` | Watching time is over. Someone other than the fixer checks it: another session, another AI, a person. Then `close NAME --by WHO --note HOW`. |

## Second opinions from other AIs (optional, off by default)
`~/.bg-lights/reviewers.json` holds a list of commands, e.g. `["my-other-ai --stdin"]`. When the watching time is over each gets the cause, evidence and numbers on stdin and answers `AGREE` or `DISAGREE`. That text leaves your computer if the command calls a cloud AI: ask the user before creating the file, and keep secrets out of names, causes and commands. Opinions are hints; check them yourself.
