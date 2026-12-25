#!/usr/bin/env python3
"""why: prove that a "fixed" problem stays fixed.  修好的問題，持續量它有沒有再發生。

  why.py add NAME --cause TEXT --evidence TEXT --count CMD --proof CMD --until YYYY-MM-DD --fixer WHO [--limit 0] [--unit times]
  why.py check                      measure everything now
  why.py light                      for a bg-lights light: measures once an hour, exit 1 when something needs attention
  why.py close NAME --by WHO --note HOW
  why.py list

--count prints one number: how often the problem came back ($SINCE = when it was registered). Above --limit = it is back.
--proof prints a number above 0 to show the same ruler can see anything at all. No proof, no registration.
Optional second opinions: put commands in ~/.bg-lights/reviewers.json, e.g. ["my-ai --model x"]. Each one gets the text
on stdin and must answer "AGREE" or "DISAGREE" on its first line. Nothing is sent anywhere unless you create that file.
"""
import datetime, fcntl, json, os, re, subprocess, sys, time
HOME = os.path.expanduser(os.environ.get("LIGHTS_HOME", "~/.bg-lights"))
P = lambda n: os.path.join(HOME, n)
now = lambda: datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
OK, BACK, BLIND, REVIEW, CLOSED = "watching", "back", "cannot-measure", "needs-review", "closed"


def jload(path, default):
    return json.load(open(path)) if os.path.exists(path) else default   # a broken file must fail loudly, not look empty


def jsave(path, data):
    with open(path + ".tmp", "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)


def measure(cmd, since):
    """A number, or None. "Could not measure" is never the same as "did not happen"."""
    try:
        r = subprocess.run(["/bin/bash", "-o", "pipefail", "-c", cmd], capture_output=True, text=True, timeout=25,
                           env={**os.environ, "SINCE": since})
        return float(r.stdout.strip()) if r.returncode == 0 else None
    except (ValueError, subprocess.TimeoutExpired):
        return None


def clean(text):
    home = os.path.expanduser("~")
    text = str(text).replace(home, "~").replace(os.path.basename(home), "USER")
    return re.sub(r"[\w.+-]+@[\w.-]+|https?://\S+|\b\d{1,3}(\.\d{1,3}){3}\b", "(removed)", text)


def reviews(x):
    nums = [n for _, n, _ in x["log"]]
    q = clean(f"""You are an outside auditor. Judge only from the text below. First line: AGREE or DISAGREE. Then at most 3 short reasons.
Problem: {x['name']}\nClaimed root cause: {x['cause']}\nEvidence and fix: {x['evidence']}
Recurrence counter (above {x['limit']} {x['unit']} = it is back): {x['count']}\nProof the counter works: {x['proof']}
Measured {len(nums)} times since {x['since']}, failed {nums.count(None)}, highest {max([n for n in nums if n is not None], default='none')}
Question: does this support "fixed, safe to close"? Could the counter be blind? If the data is thin, DISAGREE.""")
    out = []
    for cmd in jload(P("reviewers.json"), []):
        try:
            t = subprocess.run(["/bin/bash", "-c", cmd], input=q, capture_output=True, text=True, timeout=60).stdout.strip()
        except subprocess.TimeoutExpired:
            continue
        m = re.match(r"\W*(DISAGREE|AGREE)", t, re.I)
        if m:
            out.append([cmd.split()[0], m[1].upper() == "AGREE", t[:600]])
    return out


def check(rows):
    for x in rows:
        if x["state"] == CLOSED:
            continue
        proof, n = measure(x["proof"], x["since"]), measure(x["count"], x["since"])
        s = BLIND if not proof or n is None else BACK if n > x["limit"] else REVIEW if now()[:10] >= x["until"] else OK
        x["was_back"] = x.get("was_back", False) or BACK in (s, x["state"])
        if s != BLIND and x["was_back"]:
            s = BACK      # it came back once: investigate again and re-add, it never heals itself
        x["log"] = (x["log"] + [[now(), n, s]])[-200:]
        if s == REVIEW and x["state"] != REVIEW:
            x["reviews"] = reviews(x)
        x["state"] = s


def show(rows):
    for x in rows:
        last = x["log"][-1][1] if x["log"] else "?"
        print(f"{x['state']}  {x['name']}  {last} {x['unit']}  until {x['until']}" + (f"  (wrong before: {len(x['before'])})" if x["before"] else ""))
        for who, agree, text in x.get("reviews", []):
            print("   ", who, "AGREE" if agree else "DISAGREE", text.replace("\n", " ")[:200])


def main(a):
    os.makedirs(HOME, exist_ok=True)
    o = {a[i][2:]: a[i + 1] for i in range(len(a) - 1) if a[i].startswith("--")}
    cmd = a[0] if a else "list"
    with open(P("why.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        rows = jload(P("why.json"), [])
        if cmd == "add":
            miss = [k for k in ("cause", "evidence", "count", "proof", "until", "fixer") if not o.get(k)]
            if miss:
                sys.exit("missing: " + ", ".join(miss))
            if datetime.date.fromisoformat(o["until"]) < datetime.date.today():
                sys.exit("--until is in the past")
            if not measure(o["proof"], now()):
                sys.exit("--proof must print a number above 0: the ruler has not shown it can see anything")
            if measure(o["count"], now()) is None:
                sys.exit("--count did not print a number")
            old = [x for x in rows if x["name"] == a[1]]
            new = {k: o[k] for k in ("cause", "evidence", "count", "proof", "until", "fixer")}
            new.update(name=a[1], limit=float(o.get("limit", 0)), unit=o.get("unit", "times"), since=now(), state=OK, log=[],
                       before=[b for x in old for b in x["before"] + [[x["since"], x["cause"], x["state"]]]])
            rows = [x for x in rows if x["name"] != a[1]] + [new]
            check(rows[-1:])
        elif cmd == "check" or (cmd == "light" and time.time() - (os.path.getmtime(P("why.ok")) if os.path.exists(P("why.ok")) else 0) > 3600):
            check(rows)
            open(P("why.ok"), "w").write(now())
        elif cmd == "close":
            x = next((x for x in rows if x["name"] == a[1]), None) or sys.exit("no such entry")
            if x["state"] != REVIEW:
                sys.exit(f"state is {x['state']}: only {REVIEW} can be closed")
            if not o.get("note") or not o.get("by") or o["by"].strip().lower() == x["fixer"].strip().lower():
                sys.exit("someone other than the fixer must check it, and say how (--by, --note)")
            x.update(state=CLOSED, by=o["by"], note=o["note"], closed=now())
        if cmd not in ("list",):
            jsave(P("why.json"), rows)
        if cmd == "light":
            bad = [f"{x['name']}: {x['state']}" for x in rows if x["state"] in (BACK, BLIND, REVIEW)]
            print("; ".join(bad) or f"{sum(x['state'] == OK for x in rows)} fixes still holding")
            sys.exit(1 if bad else 0)
        show(rows)


if __name__ == "__main__":
    main(sys.argv[1:])
