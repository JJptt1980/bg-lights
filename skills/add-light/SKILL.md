---
name: add-light
description: Add, change or remove a light on the bg-lights board (a watchdog that checks a background job every minute, auto-fixes it, and leaves a note for Claude when it stays red). Use when the user wants to watch / monitor / keep alive a background job, crawler, server, cron job, launchd agent or API quota, says "add a light", "加一顆燈", "接看門狗", "背景跑要有燈", or when you start a long-running background job yourself.
---

# Add a light to bg-lights / 加一顆燈

bg-lights keeps one list of things to watch: `~/.bg-lights/services.json` (override with `LIGHTS_HOME`).
Every minute `lights.py check` tests each entry → green / red / 🔥, runs its `fix` when red, re-tests, and if it is still red writes `wake.jsonl`; the plugin hook then shows that to Claude at the next prompt.

Board: http://127.0.0.1:8799 · Log: `~/.bg-lights/lights.log` · CLI: `python3 "${CLAUDE_PLUGIN_ROOT}/bin/lights.py" status`

## First time only
If `~/.bg-lights/` does not exist, run:
```bash
python3 "${CLAUDE_PLUGIN_ROOT}/bin/lights.py" install
```
(macOS installs two LaunchAgents; Linux prints a crontab line for the user to add.)

## Steps
1. **Pick how to tell it is alive** (prefer proof of progress over "process exists"):

   | The job… | check |
   |---|---|
   | writes a log / heartbeat / output file | `{"type":"file_age","path":"~/x/heartbeat"}` + `max_age_min` |
   | writes JSON with a timestamp | `{"type":"json_time","path":"…","key":"updated"}` + `max_age_min` |
   | serves HTTP | `{"type":"http","url":"http://127.0.0.1:PORT/health"}` |
   | is just a process | `{"type":"proc","pattern":"my-script.py"}` |
   | needs custom logic | `{"type":"script","cmd":"~/bin/check.sh"}` (exit 0 = green, 1st stdout line = text) |
   | is an API quota | `{"type":"quota","cmd":"…prints {\"used\":n,\"limit\":n}"}` (🔥 when used up, never "fixed") |

   If the job has no heartbeat, add one: write the current time to a file after each unit of work (at least every 5 min), also while sleeping/rate-limited.
2. **Write the fix** — one shell command that restarts it safely:
   - must not start a second copy: `pgrep -f '[m]y-job.py' >/dev/null || nohup … >> log 2>&1 &` (the `[m]` stops pgrep from matching the fix command itself)
   - must resume, not redo (the job should skip finished work).
   - launchd: `launchctl kickstart -k gui/$UID/<label>`; systemd: `systemctl --user restart <unit>`.
   - leave `fix` empty if a human must act; the light then goes straight to wake.
3. **Set thresholds**: `max_age_min` a bit longer than the job's longest normal pause; `cooldown_min` (default 10); `max_fix_per_day` (default 5); `"wake": false` to never wake Claude.
4. **Append the entry** to `services.json` (keep valid JSON; never drop other entries). Validate:
   ```bash
   python3 -m json.tool ~/.bg-lights/services.json >/dev/null && python3 "${CLAUDE_PLUGIN_ROOT}/bin/lights.py" check && python3 "${CLAUDE_PLUGIN_ROOT}/bin/lights.py" status
   ```
5. **Prove it** (a light is only done when this passes): stop the job (kill it), wait ≤2 minutes, confirm the log shows the fix and the light is green again. Tell the user the light name and what you saw.

## When the hook says a light is red
The fix ran `max_fix_per_day` times or there is no fix. Read the last lines of `~/.bg-lights/lights.log`, find the real cause, fix the job (or its check), then run `lights.py check` and confirm green. Don't just raise the threshold to hide it.
If what you did by hand can be repeated safely, put it into that light's `fix` so automation handles it next time without waking Claude, and tell the user you did.

## Remove a light
Delete its entry from `services.json`; the board drops it on the next minute.
