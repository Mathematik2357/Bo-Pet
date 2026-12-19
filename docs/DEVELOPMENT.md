# 开发环境

以下命令均从仓库根目录执行。首次接手项目先用 Git 获取团队指定分支，再进入包含 main.py 的目录。远程仓库为 Mathematik2357/Bo-Pet。Git 负责版本管理，运行程序不需要 GitHub 登录。

## Windows x64

安装 Git 和 CPython 3.14.7 x64（含 py 启动器、pip、venv）。在 PowerShell 中执行。若已配置 .venv，可以跳过创建步骤。

```powershell
py -3.14 -m venv .venv
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $python -m pip install --only-binary=:all: -r requirements.txt
& $python -m pip check
& $python -B scripts/run_tests.py
$env:DESKTOPPET_DATA_DIR = Join-Path $PWD '.local-tests/manual'
& $python main.py
```

最后两行使用隔离配置。退出后关闭这个 PowerShell 窗口即可结束临时设置。需要使用日常配置时，在新终端直接运行 `.\.venv\Scripts\python.exe main.py`，请先退出其他桌宠实例。

## Apple Silicon Mac

目标系统 macOS 14.6+。安装原生 ARM64 CPython 3.14.7、Git 和 Xcode Command Line Tools。确认 `uname -m` 为 arm64。构建需要系统的 lipo、otool、codesign、ditto、sips 与 iconutil。

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements-macos.txt
.venv/bin/python -m pip check
.venv/bin/python -B scripts/run_tests.py
DESKTOPPET_DATA_DIR="$PWD/.local-tests/manual" .venv/bin/python main.py
```

## 依赖分层

| 文件 | 内容 |
|---|---|
| requirements/runtime.txt | PyQt6、Qt6 与 CPU 监测用 psutil |
| requirements/dev.txt | 引用运行依赖，增加 Pillow 与 PyInstaller |
| requirements/windows.lock.txt | 引用开发依赖，固定 Windows 传递依赖、PE 检查工具与支持库 |
| requirements/macos.lock.txt | 引用开发依赖，固定 macOS 传递依赖和 Mach-O 工具 |
| requirements.txt、requirements-macos.txt | 原有安装入口，分别指向两个平台的锁定清单 |

使用对应平台的入口。锁定清单采用 pip 的 -r 递归引用，固定版本但未锁定文件哈希。pyproject.toml 描述解释器与工具约定，当前通过源码入口运行，不使用 pip install .。调整依赖请在独立虚拟环境验证，勿导出全局 pip freeze。Mac 构建另有版本核对，修改分层时同步检查 tools/macos_build.py。

所有互动、换装、番茄钟、音效、快捷启动和默认离线测试均无需 AI 密钥。仅手动发送 AI 聊天或确认测试连接时需要自己的凭据。不要把配置或密钥放在仓库内。

## 测试与打包

- 日常运行 `python -B scripts/run_tests.py`（这里的 python 指虚拟环境解释器）。逐个子进程运行 tests/test_*.py，Windows 另跑 windows_regression.py。使用本机回环 HTTP 模拟 AI，不访问付费服务。失败返回非零，单套超时 300 秒。需要图形桌面，Windows 原生回归可能短暂显示测试窗。
- Windows 测试包使用 `.\build.ps1 -Python (Resolve-Path .\.venv\Scripts\python.exe).Path -TestBuild`。产物在 .local-tests/build-随机编号/，只供验证。脚本还会在系统临时目录生成工作文件。EXE 验收会访问 python.org 和 pypi.org 测试 HTTPS。断网时不要将此项标记通过。
- Mac 在全新工作目录执行 `PYTHON="$PWD/.venv/bin/python" bash build_macos.sh`。输出 dist-macos，已有产物时会停止。原生流程见 [Mac 构建](MAC_BUILD.md)。跨平台静态检查可用 `python tools/macos_snapshot.py .local-tests/mac-check` 导出白名单，目标目录须不存在。
- 人工检查双系统窗口焦点、菜单、音效、缩放和重启。Mac 加测 Spaces、Retina 和人物旧帧轮廓。模拟测试不替代原生验收。

## 常见问题

- 缺模块时，检查 `python -c "import sys; print(sys.executable)"` 是否为仓库 .venv，再用同一解释器安装依赖。
- 找不到 wheel 时先核对 Python 小版本、系统架构和网络代理。不要关闭 TLS 验证。
- 找不到角色时检查 assets 是否与 main.py 同级、主图可解码。不要直接运行 desktop_pet/app.py。
- 旧设置影响调试时使用上述独立目录。不要删除日常配置或公开含有聊天内容的日志。
