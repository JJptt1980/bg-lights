#!/bin/bash
# Demo background job: writes a heartbeat file every 20 seconds.
# 範例背景工作：每 20 秒寫一次心跳檔。
HB="${LIGHTS_HOME:-$HOME/.bg-lights}/demo/heartbeat"
mkdir -p "$(dirname "$HB")"
while true; do date +%s > "$HB"; sleep 20; done
