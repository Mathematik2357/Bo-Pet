# macOS 开发说明

支持 Apple Silicon ARM64，最低 macOS 14.6。源码和安装包的开发依赖及运行命令见 [开发指南](DEVELOPMENT.md)。打包和签名流程见 [Mac 构建](MAC_BUILD.md)，使用者可参阅 [安装说明](MAC_INSTALL.md)。

## 窗口与交互

- 人物、气泡和倒计时通过原生窗口属性跟随 Spaces。人物透明窗口关闭原生阴影，贴图按设备像素比绘制。
- 切换显示器或工作区时重新检查窗口边界。普通聊天和设置窗口保留系统焦点行为，支持中文输入法和标准复制粘贴。
- 点击菜单栏角色头像打开菜单。角色不可见时，可通过 Dock 激活 DesktopPet，再用顶部「桌宠」菜单恢复显示。按 `Command+Q` 退出。

## 用户数据与素材

- 用户数据位于 `~/Library/Application Support/DesktopPet/`，含本地设置及聊天记录。设定 `DESKTOPPET_DATA_DIR` 可独立测试，路径须位于应用包之外。
- 素材依次查找用户数据目录下的 `assets/`、`DesktopPet.app` 旁的 `assets/` 和应用内置资源。角色包结构见 [素材规范](ASSETS.md)。将扩展素材放在应用包外以维持签名。
- AI 凭据通过系统钥匙串或进程内的临时凭据保存，并按接口来源隔离。真实钥匙串授权和桌面视觉效果需在实体 Mac 上验证。
