# Bo-Pet

Windows x64 和 Apple Silicon macOS 14.6+ 的桌面伙伴。支持换装、散步、番茄钟、中英文、快捷启动和可选的 AI 聊天。

从 [GitHub Releases](https://github.com/Mathematik2357/Bo-Pet/releases/latest) 下载当前 Windows x64 或 macOS ARM64 版本。Mac 版使用 Ad-hoc 签名，尚未公证。

[快速上手](docs/DEVELOPMENT.md) · [架构](docs/ARCHITECTURE.md) · [素材](docs/ASSETS.md) · [参与协作](CONTRIBUTING.md) · [交接](docs/HANDOFF.md) · [更新记录](CHANGELOG.md) · [双系统发布](docs/RELEASE.md)

## 开发者快速启动

Windows 安装 CPython 3.14.7 x64 后在仓库根目录的 PowerShell 运行下列命令。

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B scripts/run_tests.py
$env:DESKTOPPET_DATA_DIR = Join-Path $PWD '.local-tests/manual'
.\.venv\Scripts\python.exe main.py
```

更多选项见 [双系统开发与构建说明](docs/DEVELOPMENT.md)。[Mac 安装说明](docs/MAC_INSTALL.md) 适用于已有安装包的用户。

## 快捷启动

从人物右键、托盘或 Mac「桌宠」菜单选择「快捷启动 → 管理快捷启动…」。也可打开设置的第三个标签页。添加、重命名、上移、下移、删除即时保存。快捷项为空时只有管理入口。名称保持原文，移除项目不会删除应用或文件。

- Windows 支持本地 GUI EXE 及可解析的无参数应用快捷方式。快捷方式工作目录须为空或目标所在目录。每次点击重新检查，直接启动验证过的目标。Codex 支持现有 MSIX 身份（系统可能显示 ChatGPT）。找不到时请手动选择。没有通用商店应用枚举器。
- Mac 可从「应用程序」选择含原生可执行文件的 .app。文件夹与应用分开管理。添加 HTTP 或 HTTPS 网址后用系统默认浏览器打开。只添加自己信任的目标。不要在 URL 中保存令牌、登录信息或私人参数。
- 仅在主动点常用应用按钮时查找 Codex、DeepSeek Harness 或 VS Code。Harness 支持[桌面版](https://github.com/deepseek-ai/deepseek-harness/blob/master/apps/desktop/README.md)及已经运行的本地页面。桌宠不会运行 npx、启动 Web 服务、读取聊天或代发任务。
- 用户数据目录下的 quick_launch.json 是本机明文偏好。程序退出不关闭已启动的应用。文件检查不等于验证发布者签名，请自行确认应用来源，目标移动或失效后删除快捷项重新添加。

## 语言与服务商

设置页的「界面语言 / Language」即时切换简体中文与英语。AI 页单独保存回复语言，可跟随界面、跟随当轮输入或固定中英文。明确的翻译要求优先。聊天原文保持不变。

选择服务商后可直接编辑模型 ID。Kimi 中国和国际分开设置。「高级设置」显示完整请求地址。每次切换服务商前请先保存需要保留的修改。只在点击保存后切换实际聊天配置。模型默认档 Auto 省略思考参数，可能产生较高费用，特别是 Kimi。测试连接经确认仅发一次低预算聊天请求，不能保证其他档位可用。启动和打开设置均不联网获取模型。

密钥和发送给 AI 的聊天上下文按服务商及 HTTPS 来源隔离。Windows 使用 DPAPI 保存凭据，Mac 使用钥匙串或会话内临时凭据。

## 窗口与交互

普通窗口会在打开或工作区变化时校正边界。

- 右键点击人物可见部分打开完整菜单。Mac 也可用触控板辅助点按或 Control 点按。隐藏后从托盘、状态栏或 Mac 顶部「桌宠」菜单恢复。
- 设置、聊天、专注时长及好感度窗口可退到其他应用后方。人物、气泡与倒计时保留悬浮显示。
- 开启「允许闲置散步」，关闭重力并勾选「关闭重力时允许在当前位置散步」，可在拖放高度横向散步。重新开启重力时回到工作区底部。
- Mac 人物、气泡和倒计时支持跟随多个桌面，普通窗口保留系统焦点行为。详见 [macOS 开发说明](docs/MACOS.md)。

## 开始使用

面向 Windows x64 的单文件版。将 `DesktopPet.exe` 单独复制到目标电脑的普通文件夹，双击启动。无需安装 Python 或 Qt。Apple Silicon 用户请参阅 [Mac 安装说明](docs/MAC_INSTALL.md)。右键任务栏通知区域的角色头像可显示、隐藏、换装、切换角色、计时、聊天、查看好感度、打开设置或退出。找不到时请展开隐藏图标。

无需 API Key 即可使用全部离线功能。鼠标悬停、单击、双击、拖拽分别触发表情、台词、爱心跳跃及抓取。开启重力后松手落地弹跳，关闭可自由摆放。支持自动睡觉、散步、全屏隐藏、整点问候、番茄钟、CPU 忙碌提醒、音效及 0–200% 音量控制。

分享对应平台的发布 ZIP。请勿附带用户目录、环境文件或开发者工作区。首次使用时，程序从初音默认服装、零好感度、空聊天记录和空本机凭据开始。

## 角色与配置

详见 [角色与皮肤制作](docs/ASSETS.md)。

## AI 对话设置

从托盘设置的 AI 页配置完整 HTTPS 请求端点与模型。默认使用 DeepSeek 的 deepseek-flash，采用非流式请求，关闭该模型的思考模式。在设置页确认测试连接或在聊天窗口主动发送消息时会发出请求，可能产生费用。总超时随档位在 30–180 秒之间变化，不跟随重定向。后台等待选项在 AI 对话设置中保存后生效。

在「设置 → AI 对话设置」填写自己的 API Key，默认完整地址为 `https://api.deepseek.com/chat/completions`。可修改模型后点击「保存设置」，再按「测试连接」确认一次短请求。第三方服务需要填写对应的完整 HTTPS 端点、模型与独立密钥。「清除已保存密钥」二次确认后移除本机密钥，不会删除环境变量。更换 Windows 用户或电脑后可能需要重新填写。

Windows 使用当前用户的 DPAPI 加密本机密钥，并绑定协议、主机和端口。留空可保留同来源密钥，不同来源的凭据分开保留。仅官方 HTTPS 主机及默认端口可回退读取 DEEPSEEK_API_KEY，不写入配置。请勿将凭据放入地址、模型名或仓库。

用户目录集中保存 config.json、hourly_greetings.sqlite3 和 DesktopPet.log，history/ 按需创建并保存角色聊天记录。隔离测试可在启动前设置 DESKTOPPET_DATA_DIR 指向独立临时目录，此时跳过旧配置迁移。联网使用 PyQt6 自带 QtNetwork。

退出所有实例后备份 `%APPDATA%\DesktopPet`，在目标电脑退出程序后恢复至同一路径。聊天原文与损坏备份属于隐私，请妥善保护。音量缓存位于实例专属系统临时目录，正常退出时清理。

## 跟我聊天

托盘打开「跟我聊天」。Enter 发送，Shift + Enter 换行，Esc 关闭。等待时可点取消。关闭后台等待时关窗会取消请求。开启后台等待后关窗仍会收取回复，桌宠隐藏时不补发气泡。换装保留请求；换角色、清空记忆、更换连接设置或退出会取消请求。本地取消无法保证服务商停止处理或免除费用。

聊天是可选联网功能。历史以可读 JSON 存放在用户目录的 history/ 下，每个角色独立保留最多 500 条消息（250 轮），同角色不同服装共享。主动发送会提交当前角色设定、最近最多 10 轮对话（历史约 8000 字符上限）和本次输入。仅发送同角色、同服务商且来源相同的历史。切换模型可以延续这部分上下文。在聊天窗口点击「清空记忆」并确认，会清理该角色本地记录和损坏备份，无法撤回已经发给服务商的数据。请勿输入密钥等敏感内容。
