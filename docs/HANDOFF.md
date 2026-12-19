# 开发交接

Bo-Pet 的默认分支为 `main`。应用入口为 `main.py`，动作和菜单位于 `desktop_pet/app.py`，正式资源位于 `assets/`。源码和安装包共用 `desktop_pet/core/resource_paths.py` 解析素材和用户数据目录。

1. 开发环境、依赖和测试命令见 [开发指南](DEVELOPMENT.md)。用独立数据目录运行测试，无需真实 AI Key。
2. 修改功能或素材前参阅 [架构说明](ARCHITECTURE.md)、[素材规范](ASSETS.md) 与 [协作指南](../CONTRIBUTING.md)。
3. 动作图、音效和图标生成器位于 `tools/`。角色台词与界面文案的本地化入口见素材规范。
4. 发版以 `VERSION` 为准。默认分支上的手动工作流从同一提交构建两个平台。下载、校验及发布原包的方法见 [发布指南](RELEASE.md)。
