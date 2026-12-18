# 程序结构

```mermaid
flowchart TD
    Entry[main.py] --> App[desktop_pet/app.py]
    App --> Core[core 配置与资源]
    App --> Pet[pet 绘制]
    App --> UI[ui 聊天与设置]
    App --> Services[services 计时与系统功能]
    UI --> AI[ai 会话与网络]
    AI --> OS[platforms 系统适配]
    Services --> OS
    Core --> Assets[assets 角色及翻译]
```

## 修改入口

| 需求 | 先读这些代码 |
|---|---|
| 启动、主菜单、设置、桌宠动作状态与优先级 | desktop_pet/app.py 的 main、PetMenus、SettingsDialog、DesktopPet |
| DPR 缩放、透明绘制和贴图缓存 | pet/character_sprite.py 和 app.py 的绘制调用 |
| 配置、新字段、旧版迁移 | core/config.py、core/resource_paths.py |
| 角色扫描、服装、台词与语言 | core/asset_catalog.py、dialogues.py、i18n.py |
| 聊天窗和气泡 | ui/chat_window.py、bubble.py、ai_settings.py |
| 服务商、凭据、网络 | ai/ai_providers.py、ai_security.py、ai_client.py |
| 上下文、取消与持久化 | ai/chat_session.py、chat_history.py |
| 番茄钟、CPU、快捷启动、声音 | services/ 下各独立模块 |
| Windows 全屏、快捷方式 | platforms/windows/ |
| Mac Spaces、阴影、钥匙串 | platforms/macos/ |
| 打包自检 | desktop_pet/diagnostics.py、tests/ 与 tools/ |

表内短路径均相对 desktop_pet/。根目录 main.py 仅调用应用入口。动作状态机仍在 app.py，避免在迁移目录时同时重写交互。

## 数据边界

源码从仓库根目录取 assets，打包后分别解析 PyInstaller 资源根和 Mac 应用包 Resources。外部扩展按平台查找。角色资源与皮肤单独解析，详见 [素材说明](ASSETS.md)。

用户数据位于 Windows 的 `%APPDATA%\DesktopPet` 或 Mac 的 `~/Library/Application Support/DesktopPet`。配置、快捷项、整点记录和聊天历史均为用户数据。隔离测试通过 DESKTOPPET_DATA_DIR 指定临时目录。Windows 使用 DPAPI，Mac 使用钥匙串。聊天历史按角色存储，发往服务商的上下文还需校验来源。更换设备勿直接复用凭据。

## 修改后验证

在根目录运行统一回归。新增运行模块需同步 Mac 快照白名单。新增正式资源需调整 Windows 与 Mac 的清单、计数和对应测试。仅修改 UI 时也要检查中英文长文本、小屏和高 DPI。
