#!/bin/bash
# 重启当前用 USB 连接的 iPad，用来清除卡死的屏幕采集服务。
#
# 什么时候用：手写共享一直显示“正在连接/画面中断”，events.log 里反复出现
#   AVFoundationErrorDomain -11800 ← NSOSStatusErrorDomain -308 "smUnExBusErr"
# 且系统日志里有 “valeria connection not seen”。这是 iPad 端采集服务卡死
# （Apple 已知问题 FB21608780），拔线、换线、重启 app 都没用，只能重启 iPad。
#
# 可选依赖：uv（通过 uvx 运行 pymobiledevice3）。只重启 iPad，不动 Mac。
set -euo pipefail
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

if ! command -v uvx >/dev/null 2>&1; then
    echo "未检测到 uvx（可选依赖，用于调用 pymobiledevice3 重启 USB 连接的 iPad）。"
    echo "请先安装 uv（https://docs.astral.sh/uv/），或直接在 iPad 上手动重启。"
    read -r -p "按回车退出…" _
    exit 1
fi

echo "正在查找 USB 连接的 iOS 设备…"
devices="$(uvx --from pymobiledevice3 pymobiledevice3 usbmux list --usb --simple)"

# 兼容 macOS 自带 Bash 3.2（不使用 mapfile）
udids=()
while IFS= read -r udid; do
    [ -n "$udid" ] && udids+=("$udid")
done < <(python3 -c 'import json, sys
for u in json.load(sys.stdin):
    if u:
        print(u)' <<<"$devices")

count="${udids[@]+${#udids[@]}}"
count="${count:-0}"

if [ "$count" -eq 0 ]; then
    echo "没有找到 USB 连接的设备。请先插好 iPad 的数据线再运行。"
    read -r -p "按回车退出…" _
    exit 1
fi
if [ "$count" -gt 1 ]; then
    printf '检测到多个设备：%s\n' "${udids[*]}"
    echo "请只保留 iPad 再运行一次，避免重启错设备。"
    read -r -p "按回车退出…" _
    exit 1
fi

printf '将重启 iPad %s（约 30 秒）。\n' "${udids[0]}"
read -r -p "现在重启？[y/N] " answer
case "$answer" in
    y|Y) ;;
    *) echo "已取消。"; exit 0 ;;
esac

echo "正在重启…"
if ! uvx --from pymobiledevice3 pymobiledevice3 diagnostics restart --udid "${udids[0]}" --reconnect; then
    echo
    echo "重启命令执行失败，请检查 iPad 是否已解锁并信任此电脑。"
    read -r -p "按回车退出…" _
    exit 1
fi
echo
echo "iPad 已重启。等它回到锁屏后解锁，再打开“手写共享”。"
read -r -p "按回车退出…" _
