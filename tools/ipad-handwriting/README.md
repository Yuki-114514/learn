# 手写共享（可选工具，仅 macOS 14+）

> **可选附加工具**：仅支持 **macOS 14+** 与 USB 连接的 iPad，不是学习系统的必需组件。Linux / WSL 或无 iPad 的学习者直接发送截图或手写照片即可（见 `system/PROTOCOL.md` §11）。

本机小工具：通过 USB 读取已信任的 iPad 屏幕，在窗口中实时显示，并每秒检查一次画面、有变化时更新一张原始尺寸 PNG。只有当前画面被保留；不录视频、不联网、不运行 AI。

---

## 首次使用

1. 用支持数据传输的数据线连接 iPad 和 Mac，解锁 iPad，按系统提示信任此电脑。
2. 构建并打开 `手写共享.app`，首次需在下拉框明确选择你的 iPad，再点击“开始共享”。系统可能同时枚举其他外部采集设备，请不要选择它们。
3. macOS 首次询问画面采集权限时允许“手写共享”。USB 设备画面通过系统的视频采集 API 读取，因此系统可能将权限称为“相机”。工具不会选择 Mac 内置摄像头，也不采集音频。
4. 在 iPad 打开你习惯的笔记软件书写，电脑窗口会实时显示相同画面。

如果访达已识别并配对 iPad，但工具没有列出设备，保持 iPad 解锁后重新插拔一次数据线，再等待设备列表刷新；不需要为手写共享设置访达备份。

---

## 日常使用

- 上次选择的设备会被记住；以后打开应用会自动尝试连接同一设备。
- 窗口按钮可开始/停止；菜单栏 `✎ 手写` 也提供开关和显示窗口入口。
- 收到画面后窗口按 iPad 画面比例自动缩放到屏幕可见范围内；只在画面尺寸变化（首帧、旋转）时调整，之后手动拖动的大小会保留。
- 画面顶部的 `09:41`、满格信号和 100% 电量不是故障：iOS 在 USB 屏幕采集时会替换成固定演示状态栏，页面内容不受影响。
- 关闭预览窗口或退出应用会停止共享并移除当前缓存图片。
- 超过 8 秒没收到画面时清除旧图，重置屏幕采集设备列表后约 2 秒重试同一设备；连续 3 次连接均无帧时按 0 / 30 / 60 秒退避在后台自动重启（不抢焦点）；读取脚本在画面超过 5 秒时即拒绝返回。
- 连接事件记录在 `~/Library/Application Support/HandwritingBridge/events.log`（超过约 250 KB 轮转为 `events.1.log`）。
- 若遇到 iPad 端采集服务卡死（例如日志出现 `-11800` / `-308 smUnExBusErr` 或系统日志提示 `valeria connection not seen`，常见于共享期间在 iPad 控制中心点“停止镜像”，对应 Apple 已知问题 FB21608780），重启 iPad 后即可恢复，平时请从 Mac 端停止共享。附带的 `重启iPad.command` 提供可选的 USB 一键重启（依赖可选工具 `uvx pymobiledevice3`，也可直接在 iPad 手动重启）。

---

## 学习时读取

学习者说“看一下手写”时，在仓库根目录运行：

```sh
python3 tools/ipad-handwriting/read-current.py
```

- 只有 `mode=sharing`、图像时间不超过 5 秒，且 PNG 的 SHA-256 与 `status.json` 一致时，脚本才返回系统临时目录（`$TMPDIR`）中的独立快照路径 `path`。
- 代理打开该临时快照后，须先核对模糊或易混符号再讨论推理；读取失败时**不得**把历史图片当作当前画面。
- 实时缓存位于 `~/Library/Application Support/HandwritingBridge/`（`latest.png`、`status.json`、`events.log`），不要加入 Git 或公开。临时快照不会自动成为掌握证据，正式证据须按课程协议另行记录。

---

## 构建、安装与自检

需要 **macOS 14+** 与 Xcode Command Line Tools（`swiftc`、`codesign`），主工具无第三方运行依赖。

默认 Bundle Identifier 为 `local.learn.handwriting-bridge`，可通过环境变量 `HANDWRITING_BUNDLE_ID` 覆盖：

```sh
# 仅构建到 tools/ipad-handwriting/build/手写共享.app（不安装、不启动）
bash tools/ipad-handwriting/build.sh

# 如需自定义 Bundle ID：
HANDWRITING_BUNDLE_ID="org.example.handwriting-bridge" bash tools/ipad-handwriting/build.sh

# 可选：安装到 ~/Applications/手写共享.app（或双击 启动手写共享.command）
bash tools/ipad-handwriting/install.sh

# 运行离线单元测试（跨平台可运行）
python3 -B -m unittest tools/ipad-handwriting/test_read_current.py tools/ipad-handwriting/test_restart_script.py -v
```

构建出的二进制还提供两个只读/合成模式：
- `Contents/MacOS/HandwritingBridge --devices`：仅枚举候选设备，不启动采集。
- `Contents/MacOS/HandwritingBridge --self-test`：使用合成图片检查保存与停止清理，不代表真实 iPad 画面或系统权限已通过。

---

## 验证边界

编译、设备枚举、读取脚本单测和合成图片自检与真实 iPad 画面采集属于不同验证层。正式用于学习前，建议在自己的 iPad 上写两行公式和一个带标号的小图，确认预览与 `read-current.py` 快照方向一致、符号清晰，并验证手动停止或拔线后旧图会被拒绝。不同 iPadOS / macOS 版本对公开采集 API 的支持可能存在差异，请以实机为准。
