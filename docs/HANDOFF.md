# DesktopPet 开发交接

## 当前状态

Bo-Pet 的 GitHub 默认分支为 main，本地主开发目录为 MyCode/Bo-Pet。首次提交 ec30b35 从原仓库 v1.1.1（d00dcce44538ee53095e5067cc16490a8ce5e99e）提取源码和 41 个正式运行资源。PM-1 已合入 main。

原 DesktopPet 仓库保留为存档，包含 v1.0.0、v1.1.1 和实验分支 codex/experimental-agent-dlc11（f859eaa）。历史版本资料见原库对应标签的 docs/HANDOFF.md。不要在原目录继续开发，也不要从新仓库执行旧库的归档命令。

## 接手步骤

1. 确认 git status -sb、git log -3 --oneline 和当前工作路径。不要把本地用户配置纳入提交。
2. 依照 [开发指南](DEVELOPMENT.md) 创建虚拟环境并运行 scripts/run_tests.py。
3. 阅读 [架构](ARCHITECTURE.md)、[素材](ASSETS.md) 与 [协作指南](../CONTRIBUTING.md)。测试用独立数据目录，不用真实 Key。
4. 程序入口仍为 main.py，动作和菜单位于 desktop_pet/app.py。生成器通过 python -m tools.generate_assets 或 python -m tools.generate_sounds 调用。源码和打包共用 desktop_pet/core/resource_paths.py。

## 验收边界

Windows 使用 CPython 3.14.7 x64。PM-1 已对迁移前后运行五套 test_*.py 和 Windows 回归，迁移后另在新 venv 试打包验证。旧版 Mac M3 验收仅对应原 v1.1.1。PM-1 更新了 Mac 清单和导入路径，原生构建、签名、Finder 启动、重影与 Spaces 要在真实 Mac 再确认。未发布新版。

## 双系统发布

VERSION 是发布版本的唯一输入。默认分支由 release.yml 手动触发双系统构建。使用 scripts.release 下载核对同一次运行的 ZIP，按 [发布指南](RELEASE.md) 建立草稿并在人工验收后发布。原私有 Mac 快照工作流保留备用。两个系统的功能逻辑本轮沿用 v1.1.1 基线。

[更新日志](../CHANGELOG.md) 内 PM-1 之前的提交与路径指向原始开发档案。
