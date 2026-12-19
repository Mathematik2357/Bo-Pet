# macOS 构建

正式版本通过 [双系统发版流程](RELEASE.md) 在原生 ARM64 运行器构建。开发者也可在 Apple Silicon Mac 上使用 CPython 3.14.7 和 Xcode Command Line Tools 本地验证。

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements-macos.txt
PYTHON="$PWD/.venv/bin/python" bash build_macos.sh
.venv/bin/python -B tests/macos_release.py release
```

脚本根据 `VERSION` 生成应用元数据和 ZIP 文件名，检查正式资源、Mach-O 架构及 macOS 14.6 部署目标，执行 Ad-hoc 签名，并用 `ditto` 保留应用包结构。打包后的测试验证独立应用副本及解压后的 ZIP。产物位于 `dist-macos/`，如已有同名产物，请先移至其他目录。

应用包尚未公证。分享时保留原始 ZIP，并附上校验值。测试使用独立数据目录和模拟聊天服务。
