# bg-lights 🟢🔴

**Claude 指揮多家 AI，一眼看到誰在做事。停了自動重開，修不好就留提醒，下次對話先告訴 Claude。**
Claude directs your other AIs; bg-lights shows at a glance which ones are working, restarts the ones that stopped, and leaves a note for Claude's next session when it can't fix them.

![board](docs/screenshots/board-green.png)

[中文](#中文說明) · [English](#english) · [介紹頁](https://jjptt1980.github.io/bg-lights/landing/)

---

## 中文說明

讓 Claude 當指揮：翻譯、摘要、整理資料這些雜事派給免費的 AI（你自己已經在跑的 AI 工作，或任何排程程式）去跑，Claude 只負責動腦、做決定。
問題是派出去的 AI 到底有沒有真的在做事？半夜停了、免費額度用完了，常常隔天才發現。

bg-lights 不派工，只盯著你已經派出去的工作，每分鐘看一次（一顆燈＝一個被盯的工作）：

| 看板上 | 意思 | 它會做什麼 |
|---|---|---|
| 🟢 綠 | 有在做事、多久前有動靜 | 不用管 |
| 🔴 紅 | 停了 | 照事先寫好的方法自動重開，重開後再檢查一次，真的有在做才算數 |
| 🔴 一直紅 | 自動修不好 | 不會自己吵醒 Claude；等你下次跟 Claude 說話時，先把提醒送到 Claude 面前 |
| 🔥 | 免費額度用完 | 不算故障，不亂修，等額度回來 |

Claude 修好一次，就把方法寫進那個工作的修復指令，同一個問題下次自動修。
目標：同樣的「重開一下」不要再花 Claude 的額度，額度留給真正要動腦的事。

### 修好了，真的不會再發生嗎？（0.2 新增：找真因）

AI 說「修好了」，過兩天又壞。所以多了一個 `why` skill：同一個問題第二次出現，就叫 Claude「**找真因**」。

| 步驟 | 怎麼做 |
|---|---|
| 先確認尺準不準 | 查到 0 次，可能是沒發生，也可能是紀錄早被清掉 |
| 找一個正常的來比 | 同樣的東西，為什麼那個沒壞 |
| 修完登記 | 寫下怎麼數「又發生幾次」，並證明這把尺量得到 |
| 每小時自動量 | 又發生 → 紅燈，而且不會自己變回綠；量不到 → 也是紅燈，不當成沒事 |
| 不能自己說了算 | 觀察期滿，要由修的人以外的人或別家 AI 核對才能結案 |

別家 AI 的核對預設是關的；你自己設定之後才會把內容送出去。

### 安裝（在 Claude Code 裡貼這兩行）

```
/plugin marketplace add JJptt1980/bg-lights
/plugin install bg-lights@bg-lights
```

裝好後跟 Claude 說：「**幫我裝好 bg-lights，然後幫我盯著 ○○ 這個工作**」。
Claude 會照內建的 `add-light` skill：選檢查方式、寫修復指令、實際把工作關掉一次，確認看板會變紅、再自己變回綠，才算完成。

看板：<http://127.0.0.1:8799>（只在你自己電腦上開，不對外）

### 它怎麼運作

```
services.json（你的燈清單）
   │ 每分鐘（macOS launchd／Linux cron）
   ▼
lights.py check ──► 每顆燈：檢查 → 壞了跑 fix → 重測
   │                                  │
   ├─► status.json ─► 看板網頁         └─ 一天修超過上限還壞 → wake.jsonl
   └─► lights.log（每分鐘一行）                                  │
                                    Claude Code hook ◄────────────┘
                                    （你下一次說話時提醒 Claude）
```

### 一個工作的設定長這樣

```json
{
  "name": "翻譯（免費 AI）",
  "check": { "type": "file_age", "path": "~/translate/heartbeat" },
  "max_age_min": 15,
  "fix": "pgrep -f '[t]ranslate.py' >/dev/null || nohup python3 ~/translate/translate.py >> ~/translate/log 2>&1 &",
  "cooldown_min": 10,
  "max_fix_per_day": 5
}
```

檢查方式：`file_age`（檔案多久沒更新）、`json_time`（JSON 裡的時間）、`http`（網址有沒有回應）、`proc`（程式在不在）、`shell`／`script`（自訂指令）、`quota`（額度用了多少）。完整欄位見 [docs/SPEC.md](docs/SPEC.md)。

`max_fix_per_day` 是每天自動修的上限，可以自己改，範例是每天 5 次。

### 常用指令

| 要做什麼 | 指令 |
|---|---|
| 看所有工作狀態 | `python3 <plugin>/bin/lights.py status` |
| 馬上檢查一輪 | `python3 <plugin>/bin/lights.py check` |
| 看修好的問題有沒有再發生 | `python3 <plugin>/bin/why.py list` |
| 看哪些工作在等 Claude | `python3 <plugin>/bin/lights.py wake` |
| 開看板 | `python3 <plugin>/bin/lights.py serve` |
| 裝排程 | `python3 <plugin>/bin/lights.py install` |
| 移除排程（資料保留） | `python3 <plugin>/bin/lights.py uninstall` |

資料都在 `~/.bg-lights/`（可用環境變數 `LIGHTS_HOME` 改）。

### 需求
- Python 3.8 以上（只用標準函式庫，不用裝套件）
- macOS（自動裝 launchd）或 Linux（印出 crontab 一行讓你貼）

---

## English

Let Claude be the conductor: hand chores like translating, summarizing and tidying data to free AIs, and keep Claude for thinking and deciding.
The catch: are those AIs actually still working? One dies at 2 a.m., or runs out of free quota, and nobody notices until morning.

bg-lights doesn't dispatch work. It watches the jobs you already sent out, once a minute (one light = one watched job):

| Board | Meaning | What it does |
|---|---|---|
| 🟢 green | working, last activity N min ago | nothing |
| 🔴 red | stopped | restarts it with your fix command, then re-checks it really works |
| 🔴 stays red | can't fix it | never wakes Claude on its own; the next time you talk to Claude, the problem is put in front of Claude first |
| 🔥 | free quota used up | not a failure; never "fixed", waits for quota |

Once Claude fixes something by hand, it saves the fix into that job's config, so the same problem is fixed automatically next time — and costs no more Claude quota.

### Is it really fixed? (new in 0.2: root causes)

An AI says "fixed", and two days later it is back. When a problem shows up a second time, tell Claude "**find the root cause**" and the `why` skill takes over: check the ruler first (0 results may mean the logs are gone), compare with something healthy, fix, then register how to count recurrences.
bg-lights measures it every hour. Came back → red, and it never turns green by itself. Cannot measure → red too, never "zero". When the watching time is over, someone other than the fixer has to confirm before it closes. Asking other AIs for that second opinion is off until you configure it.

### Install (paste in Claude Code)

```
/plugin marketplace add JJptt1980/bg-lights
/plugin install bg-lights@bg-lights
```

Then tell Claude: "**Set up bg-lights and keep an eye on my ___ job.**"
The bundled `add-light` skill picks a check, writes a safe restart command, and proves it by killing the job once and watching the board go red and back to green.

Board: <http://127.0.0.1:8799> (localhost only).

### A job

See the JSON example above. Check types: `file_age`, `json_time`, `http`, `proc`, `shell`, `script`, `quota`. Full spec: [docs/SPEC.md](docs/SPEC.md).

### Commands

`lights.py status | check | wake | serve | install | uninstall` — data lives in `~/.bg-lights/` (or `$LIGHTS_HOME`).

### Requirements
Python 3.8+ (stdlib only). macOS (launchd installed for you) or Linux (prints a crontab line).

---

字型 Font: JJSans (SIL OFL 1.1, see [web/fonts/OFL.txt](web/fonts/OFL.txt)) · License: MIT
