#!/usr/bin/env python3
"""bg-lights: traffic lights + self-healing watchdog for background jobs.

  lights.py check            run every light once (launchd/cron calls this every minute)
  lights.py status           one line with every light
  lights.py wake [--hook]    lights that stayed red; --hook prints only when there is something
  lights.py serve [--port N] the board on http://127.0.0.1:8799
  lights.py install [--no-launchd] / uninstall

Spec: docs/SPEC.md. Python 3 standard library only.
"""
import http.server, json, os, shutil, subprocess, sys, time, urllib.request
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser(os.environ.get("LIGHTS_HOME", "~/.bg-lights"))
P = lambda n: os.path.join(HOME, n)
LABEL = "io.github.bg-lights"
X = os.path.expanduser


def jload(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def jsave(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def log(msg):
    with open(P("lights.log"), "a") as f:
        f.write(f"{datetime.now():%m-%d %H:%M:%S} {msg}\n")


def parse_time(v):
    if isinstance(v, (int, float)):
        return float(v)
    return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()


def check(c):
    """Return (ok, age_min, text, color_or_None). ok=None means: decide by age vs max_age_min."""
    t = c["type"]
    if t == "file_age":
        p = X(c["path"])
        ts = os.path.getmtime(p)
        if os.path.isdir(p):
            ts = max([ts] + [os.path.getmtime(os.path.join(p, n)) for n in os.listdir(p)])
        return None, (time.time() - ts) / 60, "", None
    if t == "json_time":
        return None, (time.time() - parse_time(jload(X(c["path"]), {})[c["key"]])) / 60, "", None
    if t == "http":
        with urllib.request.urlopen(c["url"], timeout=10) as r:
            return 200 <= r.status < 300, 0, "", None
    if t == "proc":
        r = subprocess.run(["pgrep", "-f", c["pattern"]], capture_output=True, env={**os.environ, "LC_ALL": "C"})
        return r.returncode == 0, 0, "", None
    if t == "shell":
        return subprocess.run(X(c["cmd"]), shell=True, capture_output=True, timeout=30).returncode == 0, 0, "", None
    if t == "script":
        r = subprocess.run(X(c["cmd"]), shell=True, capture_output=True, text=True, timeout=90, stdin=subprocess.DEVNULL)
        return r.returncode == 0, 0, (r.stdout.strip().splitlines() or [""])[0], None
    if t == "quota":
        if c.get("cmd"):
            q = json.loads(subprocess.run(X(c["cmd"]), shell=True, capture_output=True, text=True, timeout=30).stdout)
        else:
            q = jload(X(c["path"]), None)
        used, limit = float(q["used"]), float(q["limit"])
        text = f"已用 {used:g}/{limit:g}"
        if used >= limit:
            return True, 0, "額度用完 " + text, "fire"
        return True, 0, text, "orange" if used >= limit * c.get("warn_pct", 0.8) else "green"
    raise ValueError(f"unknown check type {t}")


def measure(it):
    c = it["check"]
    try:
        ok, age, text, color = check(c)
        if ok is None:
            ok = age <= it.get("max_age_min", 60)
    except Exception as e:
        ok, age, text, color = False, 0, f"查不到：{e.__class__.__name__}", None
    if not text:
        if c["type"] in ("file_age", "json_time"):
            text = f"{int(age)} 分鐘前有動" if ok else f"沒在動 {int(age)} 分鐘"
        else:
            text = "正常" if ok else "異常"
    return ok, age, text, color or ("green" if ok else "red")


def run_fix(it):
    cmd = it["fix"].replace("$UID", str(os.getuid())).replace("${PLUGIN_ROOT}", ROOT)
    log(f"修 {it['name']}")   # name only: a fix command may contain secrets
    try:
        with open(P("lights.log"), "a") as lf:
            r = subprocess.run(["/bin/bash", "-c", cmd], timeout=60, stdin=subprocess.DEVNULL, stdout=lf, stderr=lf,
                               start_new_session=True)
        log(f"修 {it['name']}：exit {r.returncode}")
    except Exception as e:
        log(f"修 {it['name']} 失敗：{e}")


def run(items, state, now=None):
    now = now or time.time()
    today = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
    out, wake = [], {}
    for it in items:
        name = it["name"]
        st = state.setdefault(name, {})
        if st.get("day") != today:
            st.update(day=today, fix_count=0)
        ok, age, text, color = measure(it)
        if not ok and it.get("fix"):
            if st["fix_count"] >= it.get("max_fix_per_day", 5):
                text = "自動修不好"
            elif now - st.get("fixed_at", 0) >= it.get("cooldown_min", 10) * 60:
                run_fix(it)
                st["fixed_at"] = now
                st["fix_count"] += 1
                time.sleep(it.get("retest_wait_sec", 5))
                ok, age, text, color = measure(it)
                log(f"修完重測 {name}：{'好了' if ok else '還是壞'}")
        n = st["fix_count"]
        if not ok and n:
            text += f"・今天自動修過 {n} 次"
        if ok:
            st.pop("bad_since", None)
        else:
            st.setdefault("bad_since", now)
            if it.get("wake", True) and (not it.get("fix") or n >= 1):
                wake[name] = {"name": name, "text": text, "since": datetime.fromtimestamp(st["bad_since"]).isoformat(timespec="minutes"),
                              "fix_count": n}
        out.append({"name": name, "ok": ok, "color": color, "text": text, "age_min": round(age, 1),
                    "fix_count_today": n, "fixed_at": st.get("fixed_at")})
    return out, wake


def cmd_check():
    os.makedirs(HOME, exist_ok=True)
    items = jload(P("services.json"), [])
    state = jload(P("state.json"), {})
    res, wake = run(items, state)
    res.insert(0, {"name": "看門狗 Watchdog", "ok": True, "color": "green", "text": f"{datetime.now():%H:%M} 檢查 {len(items)} 顆燈",
                   "age_min": 0, "fix_count_today": 0, "fixed_at": None})
    jsave(P("state.json"), state)
    jsave(P("status.json"), res)
    with open(P("wake.jsonl.tmp"), "w") as f:
        f.writelines(json.dumps(w, ensure_ascii=False) + "\n" for w in wake.values())
    os.replace(P("wake.jsonl.tmp"), P("wake.jsonl"))
    line = "　".join(("✅" if x["ok"] else "❌") + x["name"] + ("" if x["ok"] else f"（{x['text']}）") for x in res[1:])
    with open(P("lights.log"), "a") as f:
        f.write(f"{datetime.now():%m-%d %H:%M} {line}\n")


def cmd_status():
    res = jload(P("status.json"), [])
    icon = {"green": "🟢", "red": "🔴", "orange": "🟠", "fire": "🔥"}
    print("　".join(f"{icon.get(x['color'], '⚪')}{x['name']}（{x['text']}）" for x in res) or "沒有資料：先跑 lights.py check")


def cmd_wake(hook):
    try:
        rows = [json.loads(l) for l in open(P("wake.jsonl")) if l.strip()]
    except OSError:
        rows = []
    if not rows:
        if not hook:
            print("沒有要處理的紅燈 / no lights waiting")
        return
    lines = "\n".join(f"- {r['name']}：{r['text']}（{r['since']} 起）" for r in rows)
    if hook:
        print(f"🚨 bg-lights：以下燈紅了、自動修不好，請先處理（看 {P('lights.log')} 最後幾行，修好後跑 lights.py check 確認轉綠）\n"
              f"bg-lights: these lights stayed red after auto-fix:\n{lines}")
    else:
        print(lines)


class Board(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=os.path.join(ROOT, "web"), **k)

    def do_GET(self):
        if self.path.split("?")[0] == "/status.json":
            body = open(P("status.json"), "rb").read() if os.path.exists(P("status.json")) else b"[]"
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, *a):
        pass


def cmd_serve(port):
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Board).serve_forever()


def plist(name, args, extra):
    a = "".join(f"<string>{x}</string>" for x in args)
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
            f'"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>'
            f"<key>Label</key><string>{LABEL}.{name}</string><key>ProgramArguments</key><array>{a}</array>"
            f"<key>EnvironmentVariables</key><dict><key>LIGHTS_HOME</key><string>{HOME}</string>"
            f"<key>PATH</key><string>/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin</string></dict>"
            f"<key>StandardErrorPath</key><string>{P(name + '.err')}</string>{extra}</dict></plist>\n")


def agents():
    d = X("~/Library/LaunchAgents")
    return [(n, os.path.join(d, f"{LABEL}.{n}.plist")) for n in ("check", "serve")]


def cmd_install(no_launchd):
    os.makedirs(HOME, exist_ok=True)
    if not os.path.exists(P("services.json")):
        txt = open(os.path.join(ROOT, "examples", "services.json")).read().replace("${PLUGIN_ROOT}", ROOT)
        open(P("services.json"), "w").write(txt)
        print(f"範例清單 / example list → {P('services.json')}")
    me, py = os.path.abspath(__file__), sys.executable
    if no_launchd:
        return
    if sys.platform != "darwin":
        print(f"Add to crontab (crontab -e):\n* * * * * LIGHTS_HOME={HOME} {py} {me} check\n"
              f"Board: nohup {py} {me} serve &")
        return
    uid = str(os.getuid())
    for name, path in agents():
        args = [py, me, "check"] if name == "check" else [py, me, "serve"]
        extra = "<key>StartInterval</key><integer>60</integer><key>RunAtLoad</key><true/>" if name == "check" \
            else "<key>KeepAlive</key><true/><key>RunAtLoad</key><true/>"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").write(plist(name, args, extra))
        subprocess.run(["launchctl", "bootout", f"gui/{uid}/{LABEL}.{name}"], capture_output=True)
        subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", path], capture_output=True)
    print("已安裝 / installed. Board: http://127.0.0.1:8799")


def cmd_uninstall():
    for name, path in agents():
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}.{name}"], capture_output=True)
        if os.path.exists(path):
            os.remove(path)
    print(f"已移除排程，資料留在 {HOME} / launch agents removed, data kept")


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "status"
    if cmd == "check":
        cmd_check()
    elif cmd == "status":
        cmd_status()
    elif cmd == "wake":
        cmd_wake("--hook" in argv)
    elif cmd == "serve":
        cmd_serve(int(argv[argv.index("--port") + 1]) if "--port" in argv else 8799)
    elif cmd == "install":
        cmd_install("--no-launchd" in argv)
    elif cmd == "uninstall":
        cmd_uninstall()
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
