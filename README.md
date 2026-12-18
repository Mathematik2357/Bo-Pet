# DesktopPet

**v1.1.1 正式版 · Windows x64 与 Apple Silicon macOS 14.6+**

从本地归档 `releases/v1.1.1/` 选择对应平台的 ZIP，按 `SHA256SUMS.txt` 核对文件。Windows 解压后直接运行 EXE。Mac 使用 Ad-hoc 签名，尚未 Apple 公证。详见[安装说明](docs/MAC_INSTALL.md)和[更新日志](CHANGELOG.md)。

## 快捷启动

从人物右键、托盘或 Mac「桌宠」菜单选择「快捷启动 → 管理快捷启动…」。也可打开设置的第三个标签页。添加、重命名、上移、下移、删除即时保存。快捷项为空时只有管理入口。名称保持原文，移除项目不会删除应用或文件。

- Windows 支持本地 GUI EXE 及可解析的无参数应用快捷方式。快捷方式工作目录须为空或目标所在目录。每次点击重新检查，直接启动验证过的目标。Codex 支持现有 MSIX 身份（系统可能显示 ChatGPT）。找不到时请手动选择。没有通用商店应用枚举器。
- Mac 可从「应用程序」选择含原生可执行文件的 .app。文件夹与应用分开管理。添加 HTTP 或 HTTPS 网址后用系统默认浏览器打开。只添加自己信任的目标。不要在 URL 中保存令牌、登录信息或私人参数。
- 仅在主动点常用应用按钮时查找 Codex、DeepSeek Harness 或 VS Code。Harness 支持[桌面版](https://github.com/deepseek-ai/deepseek-harness/blob/master/apps/desktop/README.md)及已经运行的本地页面。桌宠不会运行 npx、启动 Web 服务、读取聊天或代发任务。
- 用户数据目录下的 quick_launch.json 是本机明文偏好。程序退出不关闭已启动的应用。文件检查不等于验证发布者签名，请自行确认应用来源，目标移动或失效后删除快捷项重新添加。

## 语言与服务商

设置页的「界面语言 / Language」即时切换简体中文与英语。AI 页单独保存回复语言，可跟随界面、跟随当轮输入或固定中英文。明确的翻译要求优先。聊天原文保持不变。

选择服务商后可直接编辑模型 ID。Kimi 中国和国际分开设置。「高级设置」显示完整请求地址。每次切换服务商前请先保存需要保留的修改。只在点击保存后切换实际聊天配置。模型默认档 Auto 省略思考参数，可能产生较高费用，特别是 Kimi。测试连接经确认仅发一次低预算聊天请求，不能保证其他档位可用。启动和打开设置均不联网获取模型。

新配置按服务商、HTTPS 主机及端口隔离密钥和外发历史。Windows 使用 DPAPI，Mac 使用钥匙串或仅本次会话。不确定来源的旧消息可在本地阅读。新格式密钥不会自动同步回旧版程序。请避免新旧程序同时写入同一配置。详见[开发与验收说明](docs/HANDOFF.md)。

## 窗口与交互

Windows 与 M3 MacBook Air（Sonoma 14.6）已完成人工验收。Mac 人物窗口关闭原生阴影并在绘制前清除透明区域，已确认重影消失。普通窗口在打开或工作区变化时校正边界。

- 右键点击人物可见部分打开完整菜单。Mac 也可用触控板辅助点按或 Control 点按。隐藏后从托盘、状态栏或 Mac 顶部「桌宠」菜单恢复。
- 设置、聊天、专注时长及好感度窗口可退到其他应用后方。人物、气泡与倒计时保留悬浮显示。
- 开启「允许闲置散步」，关闭重力并勾选「关闭重力时允许在当前位置散步」，可在拖放高度横向散步。重新开启重力时回到工作区底部。
- Mac 人物、气泡和倒计时支持跟随多个桌面，普通窗口保留系统焦点行为。详见 [Mac 开发记录](docs/MACOS.md)。下方 EXE、AppData 和 DPAPI 说明适用于 Windows。

## 开始使用

面向 Windows x64 的单文件版。将 `DesktopPet.exe` 单独复制到目标电脑的普通文件夹，双击启动。无需安装 Python 或 Qt。Apple Silicon 用户请参阅 [Mac 安装说明](docs/MAC_INSTALL.md)。右键任务栏通知区域的角色头像可显示、隐藏、换装、切换角色、计时、聊天、查看好感度、打开设置或退出。找不到时请展开隐藏图标。

无需 API Key 即可使用全部离线功能。鼠标悬停、单击、双击、拖拽分别触发表情、台词、爱心跳跃及抓取。开启重力后松手落地弹跳，关闭可自由摆放。支持自动睡觉、散步、全屏隐藏、整点问候、番茄钟、CPU 忙碌提醒、音效及 0–200% 音量控制。

分享对应平台的发布 ZIP。请勿附带用户目录、环境文件或开发者工作区。首次使用且没有可迁移配置时，程序从初音默认服装、零好感度、空聊天记录和空本机凭据开始。

## 安装与源码运行

此项目使用 Python 3.14.7。PyQt6 用于运行桌宠，Pillow 用于生成 GIF、托盘图和转换 EXE 图标，PyInstaller 用于构建 EXE。

```powershell
# 在项目根目录运行，使用已安装的 Python 3.14 x64
$petPython = py -3.14 -c "import sys; print(sys.executable)"
& $petPython -m pip install -r .\requirements.txt
& $petPython .\main.py
```

在同一项目目录执行下面的命令，可用当前的 `assets/hatsune/skins/default/character.png` 重新生成待机 GIF、点击 GIF 和托盘图。

```powershell
& $petPython .\generate_assets.py
```

## 构建 Windows 单文件 EXE

在项目根目录使用上述解释器运行：

```powershell
.\build.ps1 -Python $petPython
```

[完整构建脚本](build.ps1) 使用 `& $Python -m PyInstaller @options main.py`，其中包含 `--onefile --noconsole --name DesktopPet`、初音图标、独立临时 spec 与 work 目录，并为 41 个正式文件逐个传入 `--add-data 源路径:相对目录`。QtNetwork 及 TLS 插件由 PyInstaller 收集。正式 EXE 和 ZIP 输出到 `releases/v1.1.1/`。同名 EXE 存在时停止，不覆盖 dist 正式版。请确认回归成功且生成了相应 SHA-256 文件后再分享。构建脚本在开头输出临时目录，核验完成后可清理该次目录。

## 素材和配置

在 EXE 同级新建 `assets/<角色>/skins/<皮肤>/`，放入透明 character.png 后重启。建议使用小写英文、数字、下划线或连字符命名目录。仅安装可信资源，外部人设也会影响模型回复。角色目录不配置接口和凭据。

托盘的「切换角色」与「换装」分别选择角色和服装。初音未来（hatsune）支持默认服装（default）与连帽睡衣（pajamas），胡桃（hutao）的默认服装是往生堂堂主。

```text
assets/<角色>/
  meta.json
  tray_icon.png（可选）
  dialogues.json
  sounds/
    click.wav 或 click_1.wav、click_2.wav 等
    drop.wav 或 drop_1.wav、drop_2.wav 等
  skins/<皮肤>/
    meta.json
    character.png
    actions/
      hover.png、drag.png、sleep.png、sweat.png、walk.png、walk_2.png
```

- `tray_icon.png` 是角色级可选资源，推荐 64×64 透明 PNG。依次检查同角色的外部和内置头像。缺失、损坏或全透明时，从本角色默认皮肤主图、当前皮肤主图依次尝试在内存中裁切临时头像，均不可用时显示渐变圆球。
- `py generate_assets.py --tray-only hutao` 仅生成指定角色头像。可追加 `--crop 0.144 0 0.856 0.52` 指定去除透明边距后的左、上、右、下比例（0 到 1）。不带参数时沿用原有初音 GIF 和头像生成流程。
- 两级 `meta.json` 均使用 `{"name":"显示名称"}`，无效时显示目录名。仅列出主图能解码且有可见像素的皮肤及拥有有效皮肤的角色。隐藏目录、候选区和初音旧版 original 备份不参与菜单。
- 动作依次对应悬停、拖拽、睡觉、流汗、两帧走路。使用透明 PNG，沿用主图画布与脚底锚点。动作失效时使用同皮肤主图，缺少第二步时保留第一步与起伏。初音旧 GIF 和托盘图保留在角色目录一级。
- 源码从项目 assets 读取。打包后优先使用 EXE 同级 assets，重复路径只扫描一次。外部同名皮肤主图有效时整套覆盖，动作不跨层混用。外部主图无效时回退内置同名皮肤。
- 角色共用 `dialogues.json`。单击用 click_lines 数组，scheduled_greetings 按 HH:MM 映射到台词数组。pomodoro_start 可含 {minutes}，pomodoro_end 和 cpu_high 用于休息与高负载提醒。外部台词按字段和时段覆盖，缺项使用同角色内置内容，无可用内容时使用中性提示或跳过问候。
- 聊天人设 system_prompt 为字符串。ai_missing_key、ai_thinking、ai_timeout、ai_auth_error、ai_rate_limit、ai_insufficient_balance、ai_network_error 和 ai_error 可用字符串或数组。缺省使用同角色内置字段或中性提示。
- 音效按点击、落地独立选择外部有效集合，缺失时回退同角色内置集合，否则静音。普通与编号 WAV 一起去重，两条交替，更多时随机避开上一次。正式音效为 44.1 kHz 单声道 16 位 PCM。
- 分别运行 `py generate_sounds.py hatsune` 或 `py generate_sounds.py hutao` 重新生成对应角色音效。不带角色时沿用初音。可追加 `--output 目标目录` 隔离输出。
- current_character、current_skin 保存当前选择，skin_by_character 按角色记忆服装。启动依次尝试保存组合、同角色 default、hatsune/default。最终主图失效时提示错误并启用兜底显示。
- 两种运行方式都读写 `%APPDATA%\DesktopPet\config.json`。首次启动且该文件缺失时，源码版会尝试迁移项目根目录的旧 `config.json`，EXE 会尝试迁移 `%USERPROFILE%\MyCode\DesktopPet\config.json`。旧配置不可用时写入默认设置。AppData 中已有的配置优先。
- 窗口版的资源或配置错误会记录到 `%APPDATA%\DesktopPet\DesktopPet.log`。素材历史备份与预览保存在项目目录，个人设置随用户账号保存在 AppData。

## AI 对话设置（DLC 8A）

从托盘设置的 AI 页配置完整 HTTPS 请求端点与模型。默认使用 DeepSeek 的 deepseek-flash，采用非流式请求，关闭该模型的思考模式。在设置页确认测试连接或在聊天窗口主动发送消息时会发出请求，可能产生费用。总超时随档位在 30–180 秒之间变化，不跟随重定向。后台等待选项在 AI 对话设置中保存后生效。

在「设置 → AI 对话设置」填写自己的 API Key，默认完整地址为 `https://api.deepseek.com/chat/completions`。可修改模型后点击「保存设置」，再按「测试连接」确认一次短请求。第三方服务需要填写对应的完整 HTTPS 端点、模型与独立密钥。「清除已保存密钥」二次确认后移除本机密钥，不会删除环境变量。更换 Windows 用户或电脑后可能需要重新填写。

Windows 使用当前用户的 DPAPI 加密本机密钥，并绑定协议、主机和端口。留空可保留同来源密钥，不同来源的凭据分开保留。仅官方 HTTPS 主机及默认端口可回退读取 DEEPSEEK_API_KEY，不写入配置。请勿将凭据放入地址、模型名或仓库。

用户目录集中保存 config.json、hourly_greetings.sqlite3 和 DesktopPet.log，history/ 按需创建并保存角色聊天记录。隔离测试可在启动前设置 DESKTOPPET_DATA_DIR 指向独立临时目录，此时跳过旧配置迁移。普通首次迁移只导入已知离线设置。联网使用 PyQt6 自带 QtNetwork。

退出所有实例后备份 `%APPDATA%\DesktopPet`，在目标电脑退出程序后恢复至同一路径。聊天原文与损坏备份属于隐私，请妥善保护。旧版首次迁移仅迁移离线设置，不迁移密钥及历史。音量缓存位于实例专属系统临时目录，正常退出时清理。

## 跟我聊天（DLC 8C）

托盘打开「跟我聊天」。Enter 发送，Shift + Enter 换行，Esc 关闭。等待时可点取消。关闭后台等待时关窗会取消请求。开启后台等待后关窗仍会收取回复，桌宠隐藏时不补发气泡。换装保留请求；换角色、清空记忆、更换连接设置或退出会取消请求。本地取消无法保证服务商停止处理或免除费用。

聊天是可选联网功能。历史以可读 JSON 存放在用户目录的 history/ 下，每个角色独立保留最多 500 条消息（250 轮），同角色不同服装共享。主动发送会提交当前角色设定、最近最多 10 轮对话（历史约 8000 字符上限）和本次输入。仅发送同角色、同服务商且来源相同的历史。切换模型可以延续这部分上下文。在聊天窗口点击「清空记忆」并确认，会清理该角色本地记录和损坏备份，无法撤回已经发给服务商的数据。请勿输入密钥等敏感内容。
