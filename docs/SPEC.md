# bg-lights 程式規格

一支 Python 3 標準函式庫程式 `bin/lights.py`（不用第三方套件），macOS 與 Linux 都能跑。

## 資料夾
環境變數 `LIGHTS_HOME`，預設 `~/.bg-lights/`：
- `services.json`：燈的清單（list）。不存在時 `install` 從 `examples/services.json` 複製。
- `status.json`：最新一輪結果（list），看板讀它。
- `state.json`：每顆燈的修理次數、上次修理時間、壞掉開始時間。
- `lights.log`：每輪一行 `MM-DD HH:MM ✅名稱　❌名稱（原因）…`；修理過程也寫這裡。
- `wake.jsonl`：要叫醒 AI 的事件，一行一筆 `{"name","text","since","fix_count"}`；同一顆燈只留一筆，燈恢復就刪掉。

## 清單每筆欄位
```json
{"name": "燈名", "check": {"type": "...", "...": "..."}, "max_age_min": 60,
 "fix": "shell 指令（可空）", "cooldown_min": 10, "max_fix_per_day": 5,
 "retest_wait_sec": 5, "wake": true}
```
check.type：
- `file_age`：`path` 檔案（資料夾則看裡面最新檔）修改時間距今分鐘 ≤ max_age_min 才綠。
- `json_time`：`path` JSON 的 `key`（ISO 時間字串或 epoch 秒）距今分鐘 ≤ max_age_min。
- `http`：`url` 10 秒內回 2xx 才綠。
- `proc`：`pgrep -f pattern` 找得到才綠。
- `shell`：`cmd` exit 0 才綠（timeout 30 秒）。
- `script`：`cmd` exit 0 才綠；stdout 第一行當燈上文字（timeout 90 秒）。
- `quota`：配額燈。`cmd` 印出 JSON `{"used": n, "limit": n}`（或 `path` 讀同格式 JSON 檔）。used ≥ limit → 顏色 `fire`（額度用完，不算故障、不修、不叫醒）；used ≥ limit×warn_pct（預設 0.8）→ `orange`；否則 `green`，文字「已用 used/limit」。

路徑一律展開 `~`。

## 每輪（`lights.py check`）
1. 逐筆檢查，例外就當壞，文字「查不到：例外類別」。
2. 壞了且有 fix：今天修理次數 ≥ max_fix_per_day → 文字「自動修不好」；否則離上次修 ≥ cooldown_min → 用 bash 跑 fix（timeout 60 秒、stdin /dev/null、輸出寫進 lights.log），次數 +1，等 retest_wait_sec 秒後重測，重測好了才算綠。
3. 顏色：`green`（「N 分鐘前有動」或「正常」）、`red`（「沒在動 N 分鐘」或「異常」）、配額另見上面。修過的紅燈文字後面加「・今天自動修過 N 次」。
4. 叫醒：紅燈且（沒有 fix、或今天已修 ≥ 1 次還是紅）且 wake 不是 false → 寫/更新 wake.jsonl 那一筆。綠了就刪。
5. 寫 status.json（每筆 `{name, ok, color, text, age_min, fix_count_today, fixed_at}`，最前面加一筆「看門狗」自己的綠燈）、state.json、log 一行。寫檔用暫存檔＋os.replace。

## 其他子指令
- `serve [--port 8799]`：只綁 127.0.0.1；`/` 給 `web/index.html`，`/status.json`、`/fonts/*` 靜態檔。web 資料夾＝程式所在資料夾的 `../web`。
- `install [--no-launchd]`：建 LIGHTS_HOME、複製範例清單（已存在不蓋）。macOS：寫 LaunchAgent `io.github.bg-lights.check`（StartInterval 60，跑 check）與 `io.github.bg-lights.serve`（KeepAlive，跑 serve），然後 `launchctl bootstrap gui/$UID`（先 bootout 舊的）。Linux：印出 crontab 一行與 serve 指令。
- `uninstall`：bootout 並刪 plist，不刪資料。
- `wake`：印出 wake.jsonl；`wake --hook`：給 Claude Code hook 用，有內容時印「🚨 bg-lights：以下燈紅了、自動修不好…」並附 log 路徑；沒有就不印、exit 0。
- `status`：印一行目前所有燈狀態。

## 測試 tests/test_lights.py（unittest，暫存 LIGHTS_HOME，不碰 launchctl）
- file_age 過期 → 紅，fix（`touch 那個檔`）執行後重測轉綠。
- cooldown 內不重複修；超過 max_fix_per_day → 「自動修不好」並寫 wake.jsonl；恢復後那筆被刪。
- http 連不上 → 紅；quota 用完 → fire、不修。

## 補充
- `install` 複製範例清單時，把文字 `${PLUGIN_ROOT}` 換成 plugin 根目錄的絕對路徑（`bin/` 的上一層）。
- fix 裡的 `$UID` 要換成 `os.getuid()`。
