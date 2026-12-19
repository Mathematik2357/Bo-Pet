# 双系统发布

Windows x64 和 Apple Silicon macOS ARM64 从 GitHub 默认分支的同一个提交构建。两个安装包从 VERSION 读取版本号。Windows 使用四段数字版本，macOS 根据同一版本生成 Info.plist 字段。候选包与正式包共用元数据，手动验收后可直接发布原 ZIP。

## 从版本提交到候选包

1. 在 Bo-Pet 修改根目录 VERSION（例如 `1.1.2`）和 CHANGELOG.md，提交并合入 GitHub 默认分支。
2. 在 GitHub 的 Actions 页面运行 **Dual-platform release builds**，选默认分支。也可以用下列命令触发。
3. 等两个任务均成功，记下运行编号。下载的两个原始 ZIP 和校验文件由发版工具归档到 `releases/v<版本>/run-<编号>/`。

```powershell
gh workflow run release.yml --ref main
gh run list --workflow release.yml
.\.venv\Scripts\python.exe -B -m scripts.release <运行编号>
```

CLI 下载超时时，可以从同一次 Actions 运行下载两个产物，分别解压到同一父目录下的 `windows-x64/` 和 `macos-arm64/`，在发版命令追加 `--artifacts <父目录>`。工具继续核对运行编号、提交和里面的 ZIP 校验值。

两个任务都会使用锁定依赖，执行原生测试、构建、解压和启动复测。Mac 使用现有 Ad-hoc 签名，目标 Sonoma 14.6，未公证。GitHub 标准运行器上的测试与实体 Mac 的焦点、重影、Spaces 和音效听感分别验收。公开仓库的 Actions 产物可被有访问权限的 GitHub 用户下载。普通同学应使用正式 Release 中的 ZIP。

## 草稿与最终发布

准备 UTF-8 的本版说明文件，然后用同一个运行编号创建草稿。脚本核对工作流、源码提交、版本、架构对应的两个文件名和文件哈希，再把 ZIP、SHA256SUMS.txt 和 BUILD.json 附到同一个草稿。

```powershell
.\.venv\Scripts\python.exe -B -m scripts.release <运行编号> --draft --notes .\本版说明.md
```

从候选目录或草稿取 Windows 和 Mac 的原 ZIP 做人工验收。通过后，在 GitHub 编辑草稿并点击 **Publish release**。GitHub 发布时将新版本标签指向构建产物记录中的提交。草稿绑定的提交是固定 SHA，`main` 后续变化不会改变标签目标。验收失败时保留原候选包，在修正提交上重新运行工作流。请在发布前核对草稿的两个附件都来自同一次成功运行。若草稿上传中断，在 GitHub 草稿中补齐并按 SHA256SUMS.txt 核对，或删掉未完成的草稿后再运行同一命令。

## 单平台测试构建

Windows 在项目根目录运行 `.\build.ps1 -Python (Resolve-Path .\.venv\Scripts\python.exe).Path -TestBuild`。Mac 在原生 ARM64 环境运行 `PYTHON="$PWD/.venv/bin/python" bash build_macos.sh`，然后执行 `.venv/bin/python -B tests/macos_release.py release`。现有 Mac 私有快照工作流仍可作为诊断备用。正式双系统草稿使用同一个 GitHub 运行编号。
