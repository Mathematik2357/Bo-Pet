# DesktopPet · macOS 开发与验收

## DLC 10A · 待 Mac 实机复测

前次双系统版本已获用户首次实机验收。本轮没有构建新包。在旧 ZIP 上无法验收新功能。

`macos_ui.SpaceWatcher` 仅在原生 Cocoa 上为人物、气泡和倒计时同步普通桌面。通过 [Qt 的 NSView 句柄](https://doc.qt.io/qt-6/mixing-qt-with-other-ui-toolkits.html) 重新获取 NSWindow，以不同 ctypes 原型读取和设置 collectionBehavior，保留其余位，移除 MoveToActiveSpace 并设置 [CanJoinAllSpaces](https://developer.apple.com/documentation/appkit/nswindow/collectionbehavior-swift.struct/canjoinallspaces)。不主动加入全屏辅助空间。显示、句柄重建、工作区变更、激活和休眠后计时中断会触发复查。桥接异常只记录异常类型并保留 Qt 原行为。

实机请测试普通桌面滑动、Mission Control、全屏进出、隐藏与恢复、睡眠唤醒、外屏断开和切换缩放。确认气泡和倒计时跟随，独立聊天与设置窗口留在原桌面且不压住其他软件。测试两指辅助点按、物理 Control 点按与 Command 点按的区别，核对状态栏及全局「桌宠」菜单、系统退出项与 ⌘Q。验证输入法、⌘C/V、最小化恢复及自由散步高度。

## 历史 · DLC 9B 内部测试包 v1.1.0-rc.1

[第二次运行 49318146085](https://github.com/Mathematik2357/DesktopPet-macOS-build/actions/runs/49318146085) 成功。独立私有库提交 `0a1cdc0`，64 文件、23,649,093 字节，树 `aa42a79d85daab831c0584efe0b65e51ea43a0a6`。后续上传以远端该提交为父版本，勿直接推送本地中转库中内容相同但哈希不同的提交。不得自动重跑。

- 原始分享包位于本地 `releases/v1.1.0-rc.1/DesktopPet-v1.1.0-rc.1-macOS-arm64.zip`，大小 51,642,965 字节。云端、随附文件和 Windows 本地 SHA-256 一致，为 `77bd97a52bcb9d352da793161206882ade4a9ff2815aaae4f6155c192b1913d3`。不要在 Windows 重新压缩。
- 标准 macos-15，系统 15.8.3 arm64，Python 3.14.7、Qt 与 PyQt 6.12.1、PyInstaller 6.22.3。10 项专项检查、37 项资源、多尺寸 ICNS、82 个 ARM64 组件及依赖和签名检查通过。最低声明均不高于 14.6。仅 Ad-hoc 签名，未获 Developer ID 签名或公证。
- 源码、独立 APP 副本与 ditto 解压副本均通过 Cocoa、隔离配置、重启及退出。公开 HTTPS HEAD 返回 200，证书正常。源码使用 SecureTransport / TLS 1.2，成品选择 OpenSSL / TLS 1.3。AI 对话通过本地回环，凭据使用模拟后端。真实用户钥匙串、下载隔离、听感、触控板和 Sonoma 14.6 实机仍待[集中体验](MAC_INSTALL.md)。
- 旧端口探测在 macOS 上复现 15,033 ms 超时，未收到 HTTP 状态。新的主动截断响应测试在源码、应用及解压副本分别耗时 21、19、43 ms，均得到 RemoteHostClosedError 和 network。独立超时测试保留。每项凭请求 ID 取唯一回调，记录脱敏分类、Qt 错误、HTTP 状态和耗时。正式 AI 客户端未改，Mac 爱心字体使用 Apple Color Emoji。

### 历史 · 第一次云端运行

Windows 源码已由用户验收。9A 本地归档为 `6607ed3`。9B 已按授权向独立私有仓库推送 64 文件快照 `f1552f4`，仅触发 [运行 49314575459](https://github.com/Mathematik2357/DesktopPet-macOS-build/actions/runs/49314575459) 一次。失败后未重试，产物数量为零。下文的 9A 记录作为历史基线。

1. 在项目根目录执行 `py -B tools/macos_snapshot.py .local-tests/9b-snapshot`，目标必须不存在。初次白名单快照 64 个文件，23,646,188 字节，包括 19 个 Mac 运行模块、37 项资源、依赖、构建及测试文件、工作流和构建说明。不复制原库历史。重新生成需选新目录并核对清单和敏感信息。
2. 首次运行已确认仓库私有。任何再次上传和运行均需另行授权。仅将快照作为独立私有构建库默认分支内容，保持原库 remote 不变。只允许手动触发 [工作流](../.github/workflows/build-macos.yml)，标准 macos-15 ARM64，单任务上限 20 分钟。失败先读日志，禁止自动重试。
3. 工作流先跑源码和本地回环诊断，再用 ditto 复制和解压各自独立验收，检查动静态依赖、签名、资源、工作目录、Cocoa、TLS、模拟凭据、退出及包内容不变。仅在成功后保留分享 ZIP、校验文件和脱敏报告三天。下载后比对云端摘要与本地 Get-FileHash，不在 Windows 重压。
4. 本地通过 Windows 隔离回归、10 项专项测试、资源检查及 Bash 语法检查。Mac 成品复测见上方第二次运行。

### 2026-12-14 · 运行记录

macOS 15.8.3 arm64、Python 3.14.7、PyQt/Qt 6.12.1。专项测试 10/10。源码诊断记录 Cocoa、隔离 SQLite、三套服装、afplay 进程启动和静音、交互与部分模拟聊天通过。SecureTransport 访问 python.org 和 PyPI 均为 HTTP 200，TLS 1.2，有对端证书。未验证实际扬声器听感和真实钥匙串。

`diagnostics.py:284` 在回环未监听端口场景期望 `network`，断言失败。日志未输出实际返回码，前一个 `timeout` 是独立已通过用例。建议先记录脱敏错误码与耗时，使用可控的断开连接测试，单独保留超时检查。后续历史上限、重启、打包、签名、ZIP 及 Sonoma 14.6 成品检查未完成。

## 版本边界

DLC 9A 位于 `codex/macos-support`，基线为 Windows v1.0.0（`d8537c3`）。Mac 候选包名使用 v1.1.0-rc.1。9A 只准备源码、测试和构建流程，尚未产出或签名 Mac 应用。

优先目标为 MacBook Air Mac15,12、M3 八核、16 GB、Retina、Sonoma 14.6。最低声明为 14.6，只交付原生 arm64，不支持 Intel、Rosetta 或 Universal 2 成品。构建机可以比目标系统更新。

## 运行、数据和扩展

- 同一个 `main.py`。Windows 继续使用 APPDATA、旧版迁移、DPAPI、winsound 和原有全屏轮询。Windows 发布仍用 `build.ps1`。
- Mac 的 `~/Library/Application Support/DesktopPet/` 保存 `config.json`、`history/<角色标识>.json`、`hourly_greetings.sqlite3` 和无控制台时的 `DesktopPet.log`。音频缓存由每个实例的 TemporaryDirectory 管理。POSIX 首次建档用同目录临时文件和硬链接排他创建，后续原子替换。读不到配置时使用默认值，保存失败应检查目录权限。损坏文件请先备份。
- 两端都可在启动前设置绝对路径 `DESKTOPPET_DATA_DIR` 隔离上述文件。Mac 隔离环境也隔离第一层扩展，禁用真实钥匙串。不要把数据目录设在应用包内。聊天记录是本地文件，避免与日志、配置一起对外分享。
- Mac 依次扫描数据目录下的 `assets/`、`DesktopPet.app` **旁边**的 `assets/`、`Contents/Resources/assets/`（缺失时检查 PyInstaller 的 `_MEIPASS`）。源码模式后两层合并为项目的 `assets/`。系统可能隔离下载的应用或限制相邻路径，优先使用第一层。不要编辑已签名包。
- 按角色、皮肤目录原样使用小写文件名，注意大小写敏感卷。只安装可信的素材包。外部有效主图决定整套皮肤，缺动作回本皮肤主图，缺第二步回本皮肤第一步。角色级台词、头像和各类音效分别回退到同角色。角色包可改变发送给 AI 的人设文本，不能设置接口或选择密钥。

## 桌面与输入

`macos_ui.py` 为桌宠、气泡、爱心和倒计时保留 Tool 的失焦显示属性。聊天、设置和时长面板使用可激活窗口，编辑器沿用 Qt 输入法及标准复制粘贴。Enter 发送，Shift+Enter 换行，Esc 或红色关闭按钮沿用后台等待开关。关闭窗口不会退出桌宠。

保留 Dock 图标。点顶部菜单栏角色图标打开完整菜单。图标不可见时，通过 Dock 激活 DesktopPet，在全局「桌宠」菜单中恢复显示、聊天或打开设置，应用菜单或 ⌘Q 退出。沿用应用退出信号取消请求、停止音效和清缓存。

Retina 仍使用逻辑位置与设备像素采样。显示器增减、工作区及 DPR 变化触发合并重排，拖动和跳跃中延后更新。边界来自 availableGeometry，不预留固定 Dock 高度。Mac 不探测其他进程的全屏窗口，不要求录屏或辅助功能权限。使用原生 Spaces 和手动显示/隐藏，全屏切换体验留待实机确认。

## 凭据与联网

- `ai_security.py` 统一凭据入口。Mac 经 `macos_keychain.py` 直接调用 Security.framework 的 SecItem 系列接口。Generic Password 服务标识为 `io.desktoppet.DesktopPet.ai`，账户由规范化来源（协议、主机、端口）及随机引用组成。配置中的 `api_key_encrypted` 仅记录 Mac 引用或 Windows DPAPI 密文，不跨系统迁移凭据。
- 启动和打开设置只显示钥匙串引用状态。实际发送、测试连接或显式更新时才访问钥匙串。先写新条目再保存引用，配置写入失败时尝试撤销。替换或清除后若旧条目删除被拒，按提示在钥匙串访问中检查残留项。
- 拒绝授权时可重新输入，勾选「新输入的密钥仅本次使用」并保存，仅在本进程对应来源有效。原同来源凭据保留，退出后临时覆盖消失。临时签名重建可能再次请求授权，不降低钥匙串访问控制。不要在命令行、脚本、测试输出或截图中暴露密钥。
- 继续限制 DeepSeek 环境变量到官方来源，保留证书校验、手动阻断重定向、角色隔离、500 条历史、最近最多 10 轮上下文和请求失效规则。测试只用虚构值与回环服务。真实连接会发送对话内容并可能计费。

## 依赖与最低版本证据

[Python 3.14.7 官方安装器](https://www.python.org/downloads/release/python-3147/) 标注整体支持 10.15 起，这不代表 ARM64 可以运行在 10.15。9B 必须检查实际解释器与打包后的 Python 库。[Qt 6.12 支持表](https://doc.qt.io/qt-6/macos.html) 列出 macOS 14.4 起，构建环境建议 Xcode 16 / macOS 15 SDK 或更高。系统 Security 与 CoreFoundation 框架随 Sonoma 提供，不另装 Keychain 依赖。

9A 在 Windows 上按 PyPI SHA-256 校验对应 Mac wheel 后读取 Mach-O ARM64 切片的最低版本命令。结果只说明二进制声明。

| 依赖 | 读取到的最低系统版本 |
| --- | --- |
| PyQt6 6.12.1 | 33 个为 14.4 |
| PyQt6-Qt6 6.12.1 | 221 个为 14.4，5 个为 12.0 |
| PyQt6-sip 13.13.0、psutil 7.2.2 | 各 1 个为 11.0 |
| PyInstaller 6.22.3 | 4 个引导程序为 11.0 |
| Pillow 13.0.0（图标制作） | 26 个为 11.0 |

## 9B 构建步骤

在 Apple Silicon 的干净检出目录使用标准 GIL 版 CPython 3.14.7，确保 Xcode 命令行工具可用。下列命令仅供 9B 执行。

```bash
uname -m
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements-macos.txt
python -B tests/test_platforms.py
# 可选，单独启动源码验证离线交互
DESKTOPPET_DATA_DIR="$(mktemp -d)" python -B main.py
PYTHON="$VIRTUAL_ENV/bin/python" bash build_macos.sh
```

`tools/macos_build.py` 检查解释器、依赖及与 Windows 相同的 37 个正式资源。脚本只在独立工作区从初音主图裁切头像，通过 sips、iconutil 生成 ICNS。PyInstaller 使用 windowed、onedir、arm64 和默认临时签名。核对包内素材字节、符号链接、Cocoa、SecureTransport 插件和 Mach-O 架构及最低版本。任何未确认或高于 14.6 的二进制均应阻止交付，不能靠改 plist 或环境变量绕过。

应用标识 `io.desktoppet.DesktopPet`，版本 1.1.0，构建 11001，LSUIElement 为 false。修改元数据后重新对外层包 ad-hoc 签名，再用 codesign 深度严格验证并用 ditto 压缩。已有产物时脚本停止，请先独立归档。

- `dist-macos/DesktopPet.app`
- `dist-macos/DesktopPet-v1.1.0-rc.1-macOS-arm64.zip` 和终端 SHA-256 输出
- `dist-macos/work.*` 留作排错，不随 ZIP 分发。

临时签名不提供 Developer ID 身份或公证。签名验证成功也不能保证通过下载后的 Gatekeeper 首次启动。不要关闭系统安全机制。

## 验收边界与下一轮

1. **Windows 已运行**。项目根目录执行 `py -B tests/test_platforms.py` 与 `py -B tests/windows_regression.py`。后者在独立临时目录两次启动源码入口，调用 diagnostics 的 clean 和 restart，用本地 HTTP 替换外部探测并检查 Schannel 可用性。真实 Qt、DPAPI、文件读写、音效调用和事件循环，模拟鼠标、输入法、CPU、计时及 API 响应。未进行新 EXE 构建、真实 AI 请求或公网 HTTPS 握手。
2. **模拟及静态验证**。临时 .app 目录、损坏素材、多层回退、凭据拒绝与回滚、afplay 进程替身、窗口属性、1×/2× 离屏绘制和二进制检查样例。测试中的损坏图片和配置警告属于预期。Bash 仅通过语法检查。Windows 的完整 self-check 依赖 DPAPI，勿在 Mac 用其结果代替原生验收。
3. **9B 自动化**。参见本页顶部云端记录。凭据为内存模拟，真实钥匙串授权和真实 AI 服务不在自动化范围内。后续云端运行需另行授权。
4. **M3 / Sonoma 14.6 实机**。合并一次体验检查。确认首次启动、菜单栏头像和 Dock 备用入口、失焦显示、全屏 Spaces、左右及自动隐藏 Dock、负坐标与拔屏、Retina 边缘、触控板抓取、中文输入和 ⌘C/V/Q、后台等待、真实扬声器、钥匙串授权与重建后的再次授权。较新 runner 上的通过结果不能代替 14.6 实机。
