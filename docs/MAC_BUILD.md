# DesktopPet · 内部 Mac 构建快照

仅供私有仓库的默认分支手动运行 build-macos.yml。请勿开启 push 构建。使用原生 arm64 macOS 15 标准 runner，部署目标 14.6，单次限时 20 分钟。无需配置 API Key、Apple ID 或签名证书。

工作流使用 CPython 3.14.7、requirements-macos.txt 和 bash build_macos.sh。检查导入和资源、模拟钥匙串及回环会话，并通过无认证的公开 HTTPS HEAD 请求检查 TLS。在独立工作目录验证应用副本及 ditto 解压副本。失败时先读报错，修复后再决定是否重新运行。

仅保留 desktop-pet-arm64 构建产物三天，包含原始 ZIP、SHA-256 和报告。下载后比对校验值，Windows 不重压 APP。临时签名未经 Apple 公证。云端通过后仍需要 M3 Sonoma 14.6 人工确认。
