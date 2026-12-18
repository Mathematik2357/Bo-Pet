# DesktopPet 长期项目交接

## v1.1.1 正式基线 · 2026-12-18

后续开发从本地 main 的附注标签 v1.1.1 另建分支。通过 git rev-parse 'v1.1.1^{}' 获取提交。v1.0.0 仍保留，v1.1.0 沿用 rc.2 验收记录，没有补建标签。下方各阶段说明保留当时的构建状态。

- 双端人工验收基线 a16054245f86f8c5f14ae982d003a6675bcf6718。Windows 功能正常。M3 MacBook Air、Sonoma 14.6 已确认透明重影解决。以后仍要在真实桌面检查走停、换装、透明度和多屏，离屏像素比较不能取代窗口合成验收。
- Windows 使用 Python 3.14.7 x64、PyInstaller 6.22.3，在根目录运行 `./build.ps1 -Python $petPython`。正式版 1.1.1，数字版 1.1.1.0，无预发布标志。ZIP 解压后完成隔离首次启动、重启、外部覆盖和移除恢复，实际 HTTPS 与 DPAPI 通过。AI 请求和快捷启动用模拟目标。与候选包比较，应用及资源一致，标准库 ZIP 内 155 项逐个相同，顺序变化。
- Mac 复用私有快照 8ada31c6462af7062ca4231b8030d219021a3179，运行 49819963558。75 文件白名单经 tools/macos_snapshot.py 导出，手动工作流在 macos-15 ARM64、Python 3.14.7 上调用 build_macos.sh、tools/macos_build.py 和 tests/macos_release.py。82 个组件签名及最低版本、独立启动、ditto 解压重启、Cocoa 阴影关闭回读及 TLS 通过。Keychain 为模拟测试。正式归档只改 ZIP 外部文件名，内部版本 1.1.1、构建号 11101、最低 14.6，Ad-hoc 签名，无公证。SHA-256 为 6bc243efc5a3915bb56c62d4ed5ae2671ca87a4c38ba2fa9513d59e49974cfd1。
- 相对已验收源码，仅更新 Windows 版本元数据、构建与验收脚本、工作流产物命名和文档。没有重建 Mac。正式文件在 releases/v1.1.1/，校验见 SHA256SUMS.txt，报告及原包在 releases/v1.1.1-rc.1/。不要覆盖历史目录或在 Windows 重封 Mac 包。
- 下次发版同步核对 tools/windows-version.txt、tools/windows_candidate.py、build.ps1、Mac 构建及测试脚本、工作流文件名和 Info.plist。正式校验要求纯数字三段版本、第四段 0 且无预发布位。候选需独立目录及对应预发布规则。重大调整后同步更新本文件和 CHANGELOG.md。
- 工作助手归档 codex/experimental-agent-dlc11 固定于 f859eaa13af0ce63b34a37790fc4526d62a0202c。保存工作后用 `git switch -c codex/resume-agent codex/experimental-agent-dlc11` 恢复到独立分支，阅读该分支 docs/AGENT_ARCHIVE.md，按说明准备依赖并运行 `py -B tests/test_workspace.py`。勿直接合入正式线。

## DLC 11C · codex/dlc11-stability（历史记录）

目标 v1.1.1，候选 v1.1.1-rc.1，Mac CFBundleVersion 11101。尚未构建。Windows 新目录 releases/v1.1.1-rc.1/，Mac 构建须使用独立空输出目录。本地历史版本仅有 v1.0.0 标签，v1.1.0 指用户验收的双端 rc.2。已从 ba49d39 复现 74 文件快照摘要，与下方记录一致。没有发现独立的后续稳定修复提交。

- 由 ba49d39 引入 aed44c5（本分支 6237503）。Qt 创建人物前禁用阴影，AppKit 通过 NSView 取得窗口，仅在必要时清除并回读阴影。保留 Spaces 和全屏逻辑。py -B tests/test_render.py 比较 144 帧连续与独立绘制。临时设置 DESKTOPPET_FRAME_DIAGNOSTICS=1，人物右键 Qt PNG 在用户数据目录输出人物部件，不捕获桌面。请在 M3 Sonoma 14.6 检查胡桃走停、睡衣静止、换装、Retina 和跨桌面。
- WindowBounds 仅处理普通窗口，复用设置页滚动区。py -B tests/test_platforms.py 包含窗口边界、双语开关、角色计时器、外部皮肤回退、隐藏提醒和存储兼容测试。另跑 test_locales、test_providers、test_quick_launch、windows_regression。使用临时数据与本地回环。
- AI 工作助手独立归档在 codex/experimental-agent-dlc11（f859eaa，布局 74997b7）。恢复实验时参见该分支 docs/AGENT_ARCHIVE.md。此产品线不启动相关服务，不清理用户实验索引。保存配置时保留未知字段。不要合入实验分支。

## DLC 10C · codex/dlc10c · v1.1.0-rc.2

本次基线为 4743550。Windows 正式 EXE 与旧 Mac rc.1 保留。双端候选在 releases/v1.1.0-rc.2/，该目录不入 Git。新版不使用 dist 作为输出。请在下次构建前分配新版本，同步更新脚本、工作流、CFBundleVersion 与测试，不要覆盖候选。

### 11C 本地复核

Windows 系统目录 PATH 下运行源码回归，双阶段退出正常。跨平台 15 项、144 帧透明对比、双语、快捷启动、服务商模拟和高 DPI 离屏窗口测试通过。候选快照为 75 个文件，其中 41 个为正式资源。未发起构建。基线与本轮均用隔离配置和离屏 Qt，仅创建 DesktopPet 人物窗口，预热 1.5 秒并采样 8 秒。进程 CPU 分别为 0.4% 和 0.2%，RSS 分别为 55.9 和 55.7 MiB，人物子树定时器均为 10 个。短样本不能推断长期内存或性能差异。

### 快捷启动

- main.PetMenus.build 分别创建菜单，SettingsDialog.quick 持有唯一 QuickLaunch。通过 attach 和 refresh 同步托盘、人物与 Mac 顶部菜单，语言变化保留用户名称。
- quick_launch.py 只从 CONFIG_PATH 的同级 quick_launch.json 读取结构化数组（kind、path、name、target），QSaveFile 原子替换。管理界面的修改立即生效。没有 AI 工具接口或角色资源入口。用户配置含本机路径和网址，不要打包或打印。
- Windows 专用 launch_windows.py 从固定的 Codex 应用身份走系统激活，普通应用用 QProcess.startDetached。IShellLinkW 只读快捷方式，不调用解析搜索，也不运行链接。拒绝网络路径、参数、不匹配的工作目录和非 GUI 目标。仅检查路径与格式，未验证发布者签名或锁定程序哈希。更新替换同路径应用时仍需用户信任来源。
- Mac 检查 .app 的 Info.plist、可执行文件和 Mach-O 标记，再交给系统。网址与文件夹由 QDesktopServices 处理。只接受 HTTP(S) 和明确添加的本地页面。用户主动查找常用应用，找不到时手选。禁用自动安装、CLI 拼接、任务发送和审批。

### 构建与复核

- 运行 py -B tests/test_quick_launch.py 及 10B 四套回归。测试入口模拟打开目标。Mac 钥匙串隔离测试使用模拟存储，不接触用户钥匙串。工具 tools/windows_candidate.py 对比正式素材、两个平台清单和 Mac 快照，检查 EXE 的 GUI 子系统、内置模块、TLS 和 41 个资源字节，再从 ZIP 独立解压进行双阶段自检。
- Windows ZIP SHA-256 为 b85372e86bd85929817496d4d26caed467727c69535ad96d0b3ca972abf52bc9。Windows 本地隔离启动与重启、回环、公开 HTTPS 检查通过。未运行用户快捷目标或付费 API。
- 私有 Mac 快照 74 个文件，清单摘要 991f27e32972c8c67b1ce4f91f74aeff13439ecd91f800641eda28e77bc27ca7。只上传差异，远端树逐项核对。构建提交 bcb0319bcab5907c5e32706f65fac40b6adf5eb1，Actions 运行 49517200143。该仓库的历史与主项目独立。云端结果详见下方。
- 首次调度未取得 Runner，后续成功构建。rc.2 的 report.txt 记录 arm64、签名、部署目标、双次启动和 TLS 通过。Mac ZIP SHA-256 为 0a0d57a2bc7968e355094a7549191bb499725f4684ea1d3e71d38b44c044f345。成功运行的编号及提交未写入报告，未在线复核。
- 双系统手动重点检查菜单同步、真实应用唤起、权限及错误提示、跨桌面、语言与模型设置。请参考 [Mac 安装清单](MAC_INSTALL.md)。双系统实机通过后才考虑合并和正式标签。每次大改继续更新本文件与 CHANGELOG。

## DLC 10B · 开发分支 codex/dlc10b

基线 048bbf8。10B-1 检查点 c39b71c。以下说明适用于开发源码，后文旧版验收数字仅供追溯。

- i18n.py 通过 language.changed 刷新静态标签和动态菜单。业务 ID 固定。界面词表在 assets/locales/，英文台词在各角色 dialogues.en_US.json，按语言、角色和字段加载。外部英文缺项使用同角色内置英文或中性兜底。角色提示与回复语言策略组成一条 system 消息。界面语言即时保存，AI 回复语言随 AI 设置保存。
- ai_providers.py 集中维护预设和 plan。预算单位为输出 token 和秒。Off 512/30，Low 2048/60，Medium 4096/90，High 6144/120，Max 12288/180。Auto 无思考控制字段。DeepSeek Auto 6144/120，OpenAI 与 Gemini 4096/90，Kimi 12288/180，未知型号或非预设地址 2048/90。探测仅发一次短聊天，DeepSeek 已知型号关闭思考用 128/30，其他预设取 Low，未知模型 Auto，均为 512/60。模拟传输超时压缩至 1.5 秒。
- 核对 [DeepSeek](https://api-docs.deepseek.com/api/create-chat-completion)、[OpenAI](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)、[Gemini](https://ai.google.dev/gemini-api/docs/openai)、[Kimi 国际](https://platform.kimi.ai/docs/api/chat) 和 [Kimi 中国](https://platform.kimi.com/docs/api/chat)。OpenAI 和 Kimi 预设采用 max_completion_tokens，DeepSeek、Gemini 和自定义兼容地址用 max_tokens。Gemini 兼容层是否严格执行上限需真实账户核实。客户端预算无法保证服务商费用。
- config._migrate_ai 保留旧密文和钥匙串引用，legacy 前缀只允许原归属及来源读取，原地址非 DeepSeek 官方时归入 custom。新凭据按 provider_id 和规范化来源做 DPAPI 绑定或钥匙串账户隔离。profiles 保存每家上次参数，credentials 保存分来源密文或引用。不要将用户目录、日志、历史及凭据放入快照。
- chat_session.identity 生成服务商 ID 和规范化来源 SHA-256。只筛选两条都匹配的完整问答。角色内保留全部来源共 500 条本地记录，旧记录不主动外发。拒答、空正文、推理耗尽和截断不写入历史，不自动加预算。气泡截取约 50 个中文字符或 108 个英文字符。
- 在仓库根目录逐个运行 py -B tests/test_locales.py、py -B tests/test_providers.py、py -B tests/test_platforms.py、py -B tests/windows_regression.py。使用临时配置与回环服务。脚本构建前检查前两项，语言资源已进入双端 41 项白名单，Mac 独立快照还须包含 i18n.py、ai_providers.py 及新增测试。尚需原生 Mac、真实服务商及最终产物复核。

## DLC 10A · 源码检查点

基线为用户已验收的双系统提交 `ddff194`。本轮只在 `codex/dlc10a` 开发。已交付的 9B ZIP 和 Windows EXE 不含这些变化。

- `main.PetMenus.build` 为各入口分别创建菜单，新增子菜单放在此处。刷新调用 `refresh`，避免重复连接。Mac 全局菜单的退出项由 QuitRole 接管。普通窗口独立持有，模态确认框仍从属于交互窗口。
- 右键统一经 contextMenuEvent 命中绘制像素。左键按下前检查物理 Control。菜单暂停步态计时，关闭时扣除暂停时间并重新检查睡眠及散步条件。
- 配置 `walk_at_current_height` 默认 false，只有关闭重力时生效。未启用自由高度且无重力时允许距地面 4 个逻辑像素。以窗口当前 Y 为准，起伏只作用于内部绘制。屏幕重排时保留合法高度并修正越界。
- 本地执行 `py -B tests/test_platforms.py` 和 `py -B tests/windows_regression.py`。Mac 原生调用只做模拟，参见 [实机清单](MACOS.md)。代码沿用既有模块和依赖，Mac 快照白名单无需增加条目。

## 历史 · DLC 9B

9A 已在 Windows 人工验收并归档为 `6607ed3`。9B 第二次云端运行 49318146085 成功，原始 ZIP、校验文件和报告保存在 `releases/v1.1.0-rc.1/`，交付摘要及首次故障复现见 [Mac 进度](MACOS.md)。待 M3 / Sonoma 14.6 实机反馈，不合并、不打正式标签，未经另行授权不得重新运行或发布。

## 未发布 · DLC 9A

正式基线和下文的 Windows 验收记录保留。开发分支 `codex/macos-support` 共用现有入口，目标 Mac15,12 / M3 / Sonoma 14.6。先读 [macOS 目录、凭据、依赖证据与 9B 清单](MACOS.md)。

- `resource_paths.py` 统一解析数据目录、应用包和外部素材，`config.py` 保留 Windows 迁移，POSIX 首次写入防并发覆盖。
- `main.py` 仅在 Windows 导入全屏检测。Mac 调用 `macos_ui.install` 管理窗口、全局菜单和屏幕变化。声音继续复用 QProcess。
- `ai_settings.py` 通过 `ai_security.py` 分派 DPAPI 和 `macos_keychain.py`，隔离目录禁用原生钥匙串。切勿把正式凭据带入验收。
- 回归命令为 `py -B tests/test_platforms.py`、`py -B tests/windows_regression.py`。9B 才在原生环境使用 `requirements-macos.txt`、`build_macos.sh` 和 `tools/macos_build.py`。调整正式白名单时同时核对两个平台的构建脚本。9B 已完成内部测试版自动验收。

## 1. 接手起点与发布基线

DesktopPet 是 Windows x64 桌面陪伴工具。离线功能包括桌宠互动、角色与服装切换、问候、专注计时和负载提醒。AI 对话由用户主动配置。读者可先看[使用说明](../README.md)和[更新日志](../CHANGELOG.md)，再从 [main.py](../main.py) 的 `main()` 追踪实际装配。

| 项目 | v1.0.0 归档值 |
|---|---|
| 定版日期 | 2026-12-14 |
| 用户已验收的程序基线 | `ea289a0745ffa44f2c2a92361fc1aa2ccf141d18`（DLC 8D） |
| 附注标签 | `v1.0.0`，指向基线之后仅新增本交接文档与更新日志的提交 |
| 正式文件 | `dist/DesktopPet.exe`，60,572,932 字节，Windows GUI x64 单文件 |
| SHA-256 | `70B336A04AF5A121ECAF3421AF5BAD2199C678C8A25F8B6E967B63873FA2C055` |
| 运行 | Python 3.14.7 x64、PyQt6 6.12.1、PyQt6-Qt6 6.12.1、psutil 7.2.2 |
| 素材与构建 | Pillow 13.0.0、PyInstaller 6.22.3，见 [requirements.txt](../requirements.txt) |

**先确认所在仓库和分支。** 工作目录应为 DesktopPet 仓库根目录。可用下面的只读命令核对；后续开发分支的 HEAD 可以高于发布标签。归档哈希只对应上述文件，重建产物应单独计算。

```powershell
git rev-parse --show-toplevel
git status --short --branch
git log -5 --oneline
git rev-parse 'v1.0.0^{commit}'
git diff --name-status ea289a0 v1.0.0
Get-FileHash -Algorithm SHA256 .\dist\DesktopPet.exe
```

**维护约定**　每次完成重要 DLC 或重大架构调整，应同步更新 `docs/HANDOFF.md` 和 `CHANGELOG.md`。同时核对 README、依赖锁定、构建白名单和验收范围。未经要求不要重打已验收版本、替换素材、提交、推送或发布。

## 2. 目录、入口与模块关系

以下为 v1.0.0 的工作树概览。重复素材在第 4 节展开。标注「本地」的项目可能不会出现在新检出的仓库。

```text
DesktopPet/
├── main.py
├── config.py  resource_paths.py  asset_catalog.py  character_sprite.py
├── dialogues.py  bubble.py  sound_effects.py  windows_fullscreen.py
├── pomodoro.py  cpu_monitor.py
├── ai_security.py  ai_client.py  ai_settings.py
├── chat_history.py  chat_session.py  chat_window.py
├── generate_assets.py  generate_sounds.py  diagnostics.py
├── build.ps1  requirements.txt  .gitignore
├── README.md  CHANGELOG.md  docs/HANDOFF.md
├── assets/
│   ├── hatsune/    （含旧 GIF、original/ 历史备份及两套皮肤）
│   └── hutao/      （一套皮肤）
├── dist/DesktopPet.exe    （本地还可有带时间戳的备份）
├── asset_history/         （素材归档）
├── _asset_candidates/     （本地候选区）
├── outputs/  __pycache__/ （预览和缓存）
└── config.json            （本地旧配置，仅供迁移）
```

| 模块 | 职责与调用关系 |
|---|---|
| [main.py](../main.py) | 创建 QApplication、DesktopPet、设置窗口、聊天会话和唯一托盘。管理 FSM、鼠标事件、动画、屏幕位置、气泡优先级、菜单与退出。关闭最后一个窗口不会结束进程，托盘「退出」负责退出。 |
| [config.py](../config.py) | 统一数据路径、PetConfig、范围校验、旧版迁移、增量保存及原子替换。 |
| [resource_paths.py](../resource_paths.py) | get_resource_path 定位内置资源，asset_roots 处理外部目录与去重，校验目录键和普通文件。 |
| [asset_catalog.py](../asset_catalog.py) | AssetCatalog 扫描有效主图与元数据，选择启动组合、加载目标皮肤并提供同角色目录列表。 |
| [character_sprite.py](../character_sprite.py) | SkinSprite 解码主图、延迟加载动作，paint_sprite 统一绘制、镜像和缩放缓存。 |
| [dialogues.py](../dialogues.py) | 按字段合并台词、人设与时段，RoleDialogues.line 选句，SQLite 领取整点记录。 |
| [bubble.py](../bubble.py) | BubbleWidget 绘制、换行、定位、跟随与淡出，结束通知主窗口。 |
| [windows_fullscreen.py](../windows_fullscreen.py) | 检查 Windows 前台全屏状态，main 每 400 ms 轮询并与托盘隐藏意图合并。 |
| [sound_effects.py](../sound_effects.py) | 音效候选、去重、选曲、增益缓存、平台播放和退出清理。 |
| [pomodoro.py](../pomodoro.py) | 时长小窗、截止时间、跟随标签、补发与延迟跳跃状态。 |
| [cpu_monitor.py](../cpu_monitor.py) | 通过 psutil 非阻塞采样，向 DesktopPet 发送高负载状态变化。 |
| [ai_security.py](../ai_security.py) | 集中维护端点、模型、来源校验、DPAPI、凭据选择和供应商参数。 |
| [ai_settings.py](../ai_settings.py) | AI 设置分页、凭据来源、保存与清除、连接测试，发出 saved 信号。 |
| [ai_client.py](../ai_client.py) | 应用级 QtNetwork 客户端。创建请求、超时中止、分类错误、发送结构化 Result。 |
| [chat_session.py](../chat_session.py) | ChatSession 管理角色、会话版本、请求有效性、消息拼接及成对保存。 |
| [chat_history.py](../chat_history.py) | 角色历史路径、锁、格式验证、损坏恢复、轮次裁剪、清空标记。 |
| [chat_window.py](../chat_window.py) | 可复用聊天窗口。头像、草稿、纯文本展示、输入法组合、取消和清空确认。 |
| [generate_assets.py](../generate_assets.py)、[generate_sounds.py](../generate_sounds.py) | 离线素材生产工具，正常启动不调用。 |
| [diagnostics.py](../diagnostics.py)、[build.ps1](../build.ps1) | 显式隔离自检及单文件构建。诊断模块随包提供，测试驱动和测试素材另备。 |

运行链路有两条。桌宠由 `load_config → AssetCatalog.startup_selection → SkinSprite → paintEvent` 启动，角色目录同时供台词、图标与音效使用。聊天由 `ChatWindow → ChatSession → History.snapshot / build_messages → AIClient` 发出，结果经会话校验、成对写入后通知窗口及原有气泡。

## 3. 功能演进与定位

| 阶段 | 已实现内容 | 历史入口 |
|---|---|---|
| 基础 | 透明置顶、托盘、位置与外观、双击好感度、全屏隐藏及早期打包 | `f50c410` |
| DLC 1–2 | 角色和服装目录迁移、高清 PNG、动作锚点、拖拽和弹跳 | `6cf3bfa`、`5708be1` |
| DLC 3 | FSM、自动行为、重力开关、平滑两帧步态 | `38e687b`、`aa44c14` |
| DLC 4–5 | 气泡与 24 小时问候、番茄钟、CPU 流汗 | `b96e790`、`95f0652` |
| DLC 6 | 轻量音效、音量与缓存 | `46c4f44` |
| DLC 7A–7C | 换装、双角色、皮肤记忆、分层资源、托盘头像 | `bf32986`、`9ae11e4`（含胡桃头像） |
| DLC 8A–8B | 设置与密钥、异步客户端、人设、角色历史及上下文 | `e90a866`、`ae12d58` |
| DLC 8C–8D | 聊天窗口、后台回复、气泡联动、Windows 发布与 HTTPS 验收 | `5df5155`、`ea289a0` |

## 4. 角色、画布和声音

```text
assets/<role_id>/
├── meta.json
├── dialogues.json
├── tray_icon.png
├── sounds/
│   ├── click.wav 或 click_1.wav、click_2.wav 等
│   └── drop.wav 或 drop_1.wav 等
└── skins/<skin_id>/
    ├── meta.json
    ├── character.png
    └── actions/
        ├── hover.png   drag.png    sleep.png
        └── sweat.png   walk.png    walk_2.png
```

**标识与发现。** 初音未来 `hatsune` 有默认服装 `default` 和连帽睡衣 `pajamas`。胡桃 `hutao` 的 `default` 为往生堂堂主。两级 meta.json 使用 UTF-8 JSON 对象，例如 `{"name":"连帽睡衣"}`。缺失或无效时显示目录名。使用稳定的小写 ASCII 字母、数字、下划线或连字符，避免 Windows 保留名。修改角色 ID 会改变配置与历史对应关系。

**分层规则。** 源码按模块目录寻址；单文件模式从包内资源及 EXE 同级 `assets/` 读取，实际相同的根目录去重。跳过隐藏目录与候选区。只列出主图可解码且有可见像素的皮肤及至少有一套有效皮肤的角色。外部同名皮肤主图有效则整套优先，主图无效时回退内置同名皮肤。动作绝不跨皮肤或跨层借用。角色级资源单独解析。外部同名角色目录缺少有效 meta.json 时，显示名可能退回目录名。

**实测画布。** v1.0.0 的 21 张主图和动作图都是 RGBA PNG，尺寸为宽 × 高，单位为像素。

| 皮肤 | 主图 | hover、drag、walk_2 | sleep、sweat、walk |
|---|---|---|---|
| 初音 default | 1205×1305 | 1111×1416 | 1205×1306 |
| 初音 pajamas | 1205×1305 | 1205×1305 | 1205×1305 |
| 胡桃 default | 1205×1305 | 1205×1305 | 1205×1305 |

- 新素材优先与该皮肤主图同画布、同头部位置、同支撑脚落地线。拖拽可悬空，需检查抓取点。现有不同尺寸是已验收原件，勿为统一数字重采样。
- 窗口基准为 300×300 逻辑像素，缩放 25%–200%，实际边长受所在屏幕工作区宽高限制。不透明度 10%–100%。主图可见框优先取 Alpha ≥128 的像素，空时再看非零像素。
- 设窗口宽高为 W、H，主图可见框宽高为 w、h。静态比例为 `min(0.87W/w, 0.825H/h)`，主图可见框底部中点对齐窗口水平中心及 `0.925H + 步态偏移`。动作整张画布等比装入主图画布，水平居中、底部对齐，不按动作可见框单独放大。镜像绕窗口中心，缩放缓存区分图像、目标尺寸和设备像素比。
- 悬停、拖拽、睡眠、流汗、行走各用同名动作。仅 walk_2 失效时保留 walk 和单帧起伏；walk 失效则两帧都回退主图。其他动作无效也用当前主图。初音目录一级保留 idle.gif、click.gif，供旧动画回退使用。
- 角色头像推荐 64×64 透明 PNG。外部头像、内置头像、本角色默认主图内存裁切、当前主图内存裁切、渐变圆球依次回退。角色与换装信号复用同一托盘实例刷新，动作不会更换头像。
- 声音采用 44.1 kHz、16 位单声道 PCM WAV。click 与 drop 分别选用同角色第一个有有效文件的资源层。基础名与编号文件按音频内容去重，单条直接播，两条交替，多条随机避开上一次。无效时静默。胡桃只有两个编号点击音，不要额外添加 click.wav。
- Windows 使用 winsound 异步文件播放，macOS 分支使用受管 QProcess 调用 afplay。0% 或关音效立即停止，100% 用原件，低于 100% 的增益为 `(音量/100)^1.6`，高于 100% 线性放大，在 0.85 以上用 tanh 软限幅趋近 0.98。实例临时缓存键含绝对路径、纳秒修改时间、大小与音量。退出先停播再清理。滑块拖动只更新显示，释放或键盘防抖后提交并试听。

## 5. 桌宠运行规则

### 交互、状态与物理

- `State` 有 IDLE、SLEEPING、WALKING、DRAGGING、FALLING。按下先停下落，从当前位置接管。按下到松开的全局位移平方大于 25 判拖拽，小于 25 才进入点击判定，恰好 5 像素两者都不触发。单击等待系统双击间隔，确认后才回弹、播放点击音并说话。双击执行跳跃、爱心和好感度 +1。
- 拖拽和掉落优先于睡觉、散步。重力开启且需要掉落时，QPropertyAnimation 配合 OutBounce 落到松手屏幕 availableGeometry 的底部。首次触地信号每次掉落只发一次，后续弹跳无声。关闭重力立即停落并保存位置，重新开启时若悬空则落下，正在抓取时延后处理。
- 开启睡眠且用户闲置 180 秒会入睡，散步不重置闲置计时。按下唤醒。仅在可见、空闲、位于地面并符合交互条件时，每 15 秒约一半概率开始约 5 秒散步。16 ms 定时器按实际经过时间以 44 逻辑像素/秒移动，碰边反向，向左镜像。两帧每 275 ms 换脚，单帧周期 550 ms，内部起伏 2.5 像素，退出时清零。隐藏会停止散步并关闭气泡。
- CPU 负载属于独立显示标记。每 10 秒采样，连续 3 次超过 80% 才进入高负载并提醒一次，降至 80% 或以下恢复。流汗让位于拖拽、掉落、跳跃和休息提醒。

### 角色热切换

启动顺序为保存组合 → 同角色 default → hatsune/default。最终无有效主图时提示并走兜底。运行时先刷新目录、验证目标、准备资源并保存选择；失败保留旧状态。显式无效皮肤请求应失败。只指定角色时优先记忆皮肤，失效时尝试 default，再尝试该角色首个有效皮肤。

换装更换 SkinSprite 与缩放缓存，保留同角色台词、音效、步态、聊天草稿和请求。换角色停止旧声音、取消旧单击、关闭气泡、清理排队回复，更新目录、台词、音效、托盘头像和聊天会话。保留位置、缩放、重力、CPU 状态、音量、番茄钟截止时间和待提醒状态。好感度是现有全局配置，聊天不会触发双击互动。

### 气泡与提醒

`DesktopPet._say` 使用统一优先级，依次为休息提醒 > AI 回复 > 单击与专注开始 > CPU > 整点。气泡不抢焦点，跟随窗口并限制在屏幕工作区，顶部空间不足时显示在下方。AI 回复气泡最多 80 个字符，停留 5–8 秒，聊天窗口保留全文。休息提醒期间到达的回复先入队；隐藏、切角色、取消或清空会清理相应旧气泡。

- 整点按本地日期与 HH:MM 在 SQLite 中用联合主键去重，显示前先领取。同一时段跨角色、跨重启共享。隐藏时不弹出，当分钟恢复可以领取，过期不补发。
- 番茄钟默认 25 分钟，范围 10–60。用截止时间计算剩余，停止或重新开始清理旧计时、待补发和待跳跃。隐藏到点后有 60 秒补发窗口。拖拽或下落时先显示休息提醒，结束后再跳，不增加好感度。切角色后提醒按显示时的角色取词。

### 配置与用户目录

`config.user_data_dir()` 默认返回 `%APPDATA%\DesktopPet\`。config.json 存常规设置、外观位置、好感度、角色服装、各开关、时长、音量及 AI 配置。hourly_greetings.sqlite3、DesktopPet.log 和 history/ 分别存整点去重、窗口版日志和聊天历史。不要把这些内容写入源码、资源层、EXE 旁或解包目录。

- AppData 已有配置优先。第一次运行且没有配置时，源码检查项目根目录旧 config.json，冻结版检查 `%USERPROFILE%\MyCode\DesktopPet\config.json`。仅迁移允许的离线字段，不导入密钥、聊天或其他未知数据。测试目录覆盖会跳过迁移。
- 日常 `save_config(**changes)` 合并现有文档，只更新调用者拥有的键。使用同目录临时文件与原子替换。配置的原子写入与历史文件锁是不同机制，不应假定多个实例的配置修改会自动合并。
- 新字段同步修改 PetConfig、默认补全、类型和范围校验、设置面板及保存调用。旧版迁移白名单独立审查。回归检查拖动、双击、换装、修改音量和重启后其他字段仍保留。

## 6. AI 对话与安全边界

1. **配置来源。** [ai_security.py](../ai_security.py) 维护完整端点 `https://api.deepseek.com/chat/completions` 与默认模型 `deepseek-flash`。官方来源要求 HTTPS、精确主机名和端口 443。请求不再拼接路径。只在匹配官方来源与指定模型时带关闭思考扩展。第三方兼容接口不自动带该扩展。外部角色文件只向加载器提供允许的文案、人设、元数据和素材，不参与网络认证配置。
2. **凭据。** 临时输入优先于同来源已保存凭据，官方来源无匹配凭据时才尝试 DEEPSEEK_API_KEY。Windows 用户级 DPAPI 以规范化来源作附加绑定。模型变化不应清掉同来源密钥。自定义接口需自己的凭据。不能加密时不回退到明文。不要读取、打印、提交或复制任何人的密钥、认证头、原始请求与响应。设置中的清除操作不修改系统环境变量。
3. **角色台词。** dialogues.json 的 click_lines 是数组，scheduled_greetings 是 00:00 至 23:00 的时段数组字典。pomodoro_start 可含 `{minutes}`，另有 pomodoro_end、cpu_high。system_prompt 是独立字符串。AI 事件键为 ai_missing_key、ai_thinking、ai_timeout、ai_auth_error、ai_rate_limit、ai_insufficient_balance、ai_network_error、ai_error。事件文案可用字符串或数组。按字段和时段用外部有效值覆盖内置值，缺项使用同角色内容，再用中性兜底。初音偏音乐陪伴，胡桃自称本堂主或我，称客官或你。不要全局替换用户文字。仅使用可信外部人设。
4. **历史。** `history/hatsune.json`、`history/hutao.json` 分离，服装共用。历史为可读 UTF-8，非密钥加密存储。记录 user、assistant、正文、带时区时间戳和新消息的 provider_id、source_id，按完整轮次最多 500 条。历史文件通过路径检查、QLockFile、锁内重读和原子替换保护。损坏时备份并恢复有效轮次。清空需二次确认，清理对应损坏备份，并保留空记录及新 epoch，拒绝其他实例迟来的旧写入。
5. **请求。** 每次从角色目录读取有效人设，首条唯一 system，接最近至多 10 轮、合计约 8000 字符的完整历史，最后只追加一次当前输入（最多 1000 字符）。只发送 role 和 content。输出预算由 plan 计算，字符预算不等于 token 数。QtNetwork 异步 POST、非流式、按档位超时、手动重定向策略、证书校验开启。只读有效 content，隐藏推理与错误不进入记忆。
6. **会话生命周期。** ChatWindow 可重复打开，Enter 发送、Shift+Enter 换行、Esc 关闭。后台等待默认开启，关窗不销毁请求。关闭后台等待时关窗取消；隐藏聊天窗口后关闭并保存该开关也取消。取消保留可重试输入，切换角色清理草稿。换角色、清空、修改连接信息并保存或退出均使旧请求失效。回调须同时匹配 request_id、role_id 和版本。已成功回复但写入失败时显示临时消息和警告，不自动重发。
7. **隐私。** 正常启动、打开设置和自主行为不发送 AI 请求。主动测试连接或发送消息可能计费。更换服务商后仅发送当前服务商同源历史。取消不能保证服务商停止计费，清空不能撤回已发送数据。备份前先退出所有实例，保护整个用户目录，换电脑或用户后准备重新配置凭据。

## 7. 开发、隔离验收与发布

### 源码运行

从项目根目录的 PowerShell 运行。普通运行会使用日常用户目录；调试时先隔离。下面使用新 PowerShell 会话，变量只对当前进程和子进程生效。退出测试后关闭该会话，清理前先确认临时目录确为本次创建。

```powershell
$python = py -3.14 -c "import sys; print(sys.executable)"
& $python -m pip install -r .\requirements.txt
$case = Join-Path ([IO.Path]::GetTempPath()) ('DesktopPet-dev-' + [guid]::NewGuid().ToString('N'))
$env:DESKTOPPET_DATA_DIR = Join-Path $case 'profile'
$env:APPDATA = Join-Path $case 'roaming'
Remove-Item Env:DEEPSEEK_API_KEY -ErrorAction SilentlyContinue
& $python -B .\main.py
```

隔离变量必须在导入 config 之前设置。普通入口为 `py main.py`。测试用虚构消息及凭据，网络请求指向专用回环服务，避免发送真实配置。不要在正式设置里把远程接口降级到 HTTP。

### 回归方法

- 源码层用独立的内置和外部临时根目录注入 AssetCatalog，History 指定临时目录。Qt 事件循环下模拟按键、鼠标、CPU 样本与时间。重点覆盖同角色换装、换角失败回滚、整点不重复、提醒抢占、半空抓取、音量缓存、取消与延迟回调。测试写入失败和并发时核对原历史不丢失。
- EXE 层把单个产物复制到全新空目录，从该目录启动。先不提供外部 assets，再加测试扩展，最后移除测试扩展并重启。仅凭源码测试不能判定打包成功。
- v1.0.0 的 `--self-check` 需要外部驱动，不能只双击诊断模块。仓库保存了 diagnostics.py，发布时的临时 HTTP 服务与编排脚本没有入库。复测需按当前脚本准备以下条件，缺条件不能把自检标记为通过。

| 阶段 | 驱动准备及断言 |
|---|---|
| clean | 进程环境 DESKTOPPET_DATA_DIR 必须是系统临时目录的直接子路径，名称为 `DesktopPet-check-` 加 32 位小写十六进制 UUID，首次不要预建该目录。APPDATA 另指临时位置，移除实际密钥。设置 DESKTOPPET_CHECK_PORT 为仅绑定 127.0.0.1 的模拟服务端口，DESKTOPPET_CLOSED_PORT 为不可连接的本地端口。启动 `DesktopPet.exe --self-check clean`。 |
| restart | 沿用同一测试目录和 EXE，改用 `--self-check restart`。核对 DPAPI、角色、500 条历史和按角色清空。 |
| extension | 在测试 EXE 旁加入外部 hatsune/skins/default 有效主图和 walk，省略 hover、walk_2。再准备损坏的 pajamas 主图及一个仅含有效默认皮肤、无专属头像和人设的新角色。以 `--self-check extension` 检查同层动作和跨层资源回退。实际目录须包含 skins 层。 |
| restore | 移走本次测试用外部 assets，使用 `--self-check restore` 验证回到内置初音默认服装。 |

clean 会向 www.python.org 与 pypi.org 发无认证 HEAD 请求，并向本机服务发送模拟聊天。按 diagnostics.chat 的发送顺序应答。v1.0.0 的驱动共观察到 19 个 HTTP 请求，前 8 个包括延迟后取消的请求，第 9–13 个依次返回 401、403、402、429、503，第 14–15 个分别返回非 JSON 和缺失有效回复的 JSON，第 16 个延迟超过 15 秒。断网项走单独的关闭端口。正常请求返回标准 choices 数组。用独立线程处理每个请求，容忍已取消连接，检查人设与消息顺序但不记录正文。若事件顺序变化，以当前代码为准。

检查每阶段进程退出码、隔离目录下 checks.txt 的阶段结果和 shutdown OK。TLS 需独立核对协议、证书和 HTTP 状态，不能只看进程退出码。仅清理本轮测试数据，勿结束日常实例。

### 构建和版本归档

仅在明确安排新版本构建时运行。使用项目根目录与已安装依赖的 Python，命令如下。

```powershell
$python = py -3.14 -c "import sys; print(sys.executable)"
.\build.ps1 -Python $python
```

- 脚本调用 `-m PyInstaller --onefile --noconsole --name DesktopPet`，按文件追加 `--add-data 源路径:目标目录`，应用图标使用初音头像的项目绝对路径。spec、work 和初始产物位于独立临时目录。已有 EXE 先备份，检测到运行实例时选独立输出名。核对最终文件名后再计算 SHA-256。
- 白名单共 41 项，包括两份界面词表和两位角色新增的英文台词。每角色 meta.json、dialogues.json、tray_icon.png、sounds/drop.wav；初音另有 click.wav 与根目录 idle.gif、click.gif，胡桃另有 click_1.wav、click_2.wav。每套皮肤包含 meta.json、character.png 和六张动作图。初音 24 项，胡桃 15 项，公共词表 2 项。新内置素材必须更新脚本；不收集整个 assets、original、候选区、归档、预览或用户数据。
- 可用 PyInstaller 的 CArchiveReader 查看 toc、逐项 extract 与源文件比对。检查 QtNetwork.pyd、Qt6Network.dll、TLS 目录的 qschannelbackend.dll。先使用内置收集机制，缺项再精确补充。Qt 能列出插件不代表 HTTPS 已握手。禁止忽略证书错误。随包不需要 requests、Pillow、素材生成器或测试服务端。
- 归档前核对 `git status --short`、`git diff --check`、`git diff --cached --name-status`，只暂存明确指定文件。检查隐私、资源清单、哈希与验收记录。用户授权后本地提交，在文档完整的提交上用 `git tag -a` 添加附注标签。先检查同名标签，禁止覆盖旧标签、重写历史或未经授权推送。标签对象与其指向的 commit 是两个不同哈希。

## 8. 双对话协作

- 主开发对话维护正式代码、配置、台词、生成脚本、assets、测试及获授权的 Git 操作。
- 素材制作对话负责图片、修改、候选音效、预览和制作脚本，只写根目录 `_asset_candidates/`。两边不得同时改同一个正式文件。
- 未经用户确认，主开发对话不导入、改动、移动或删除候选。确认后按明确清单检查解码、Alpha、画布、脚线、音频格式及文件名，原样复制，逐字节核对，保留候选原件。不要复制 previews 或临时脚本。现有正式资源若需替换，先明确备份和覆盖范围。
- 制作阶段先看同尺寸并排与无起伏切换，重点检查脸、轮廓、抓取点、脚线和透明边缘。代码通过后仍需人工判断画面与声音。

## 9. 扩展清单

| 变更 | 操作与验收 |
|---|---|
| 新增角色 | 先用 EXE 旁的独立 assets 测试稳定 ID 与 skins/default/character.png。补齐两级名称、动作、台词、头像与声音。验证菜单、历史隔离和移除后启动回退。内置版本还需更新 build.ps1 的角色与文件分支。 |
| 新增皮肤 | 在同角色 skins 下新增目录。用有效主图与皮肤 meta.json 启用，补齐同服装动作。测试换装不中断请求、角色切回恢复皮肤、失效后回退。内置时修改白名单。 |
| 新动作 | 先确认触发条件、显示优先级和退出清理。复用 SkinSprite.frame 与现有锚点、缓存，按需要修改 _display_pose、状态处理和白名单。测试动作缺失、镜像、切角与隐藏。 |
| 专属音效 | 使用现有编号规则；新事件还要扩展 SoundEffects.play 的名称白名单、触发点及打包配置。将批准参数整合到 generate_sounds.py，先用 `--output` 指向临时目录比对。不要覆盖其他角色。 |
| 台词和人设 | 新系统事件同步维护 dialogues.py 的中性默认值与角色文件，再用 line 取词。AI 错误映射见 chat_session.STATUS。验证外部部分覆盖及新角色中性回退。 |
| 配置升级 | 依第 5 节增量维护，分别用缺字段、旧版、越界值、损坏数据和带未知字段的临时配置验收。不要在真实账户上试迁移。 |

工具注意事项：`py generate_assets.py` 默认会重写初音 GIF 和头像；`--tray-only <角色>` 只写对应头像，`--crop` 使用去透明边距后的归一化边界。声音工具默认目标也是正式目录。只做文档或调试时不要运行生成命令。

## 10. 已验收范围与限制

| 证据 | 可以确认的范围 |
|---|---|
| 源码隔离测试 | 配置迁移、动作回退、皮肤记忆、DPAPI、历史损坏与并发、会话失效、时间及输入事件模拟。 |
| 实际 Windows EXE | 独立目录启动、重启、外部扩展和移除恢复四阶段通过。37 个资源逐字节核对。Qt 报告 supportsSsl 为真，可用 cert-only、schannel，活动后端 schannel。两个公开站点均为 HTTP 200、TLS 1.3。 |
| 模拟服务与事件 | EXE 使用本地回环服务，检查多轮顺序、角色切换、隐藏、取消、错误、超时、清空和退出。模拟鼠标、输入法、时间和负载不等于人工观感。 |
| 用户人工验收 | 用户已确认 DLC 1–8 及正式 EXE 验收完成。未提供逐项真实服务商、跨机器或其他操作系统测试记录，不扩大结论。 |

- 仅确认 Windows x64 发行版。macOS 音效分支做过模拟，未实机验收整套应用。不同电脑的 DPI、输入法、设备音量、全屏程序、系统安全提示和未签名 EXE 的实际表现仍需目标环境检查。
- 公开站点握手不证明具体 AI 服务的密钥权限、余额、模型可用性、费用、延迟或角色输出一致性。
- 当前 Git 仍跟踪 dist/DesktopPet.exe、部分 `__pycache__` 和 `outputs` 文件。忽略规则不会自动解除历史跟踪。不要批量暂存或擅自清理。已有本地配置、候选、旧版备份与归档均须保护。
