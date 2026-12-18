# 角色与皮肤制作

## 素材和配置

在 EXE 同级新建 `assets/<角色>/skins/<皮肤>/`，放入透明 character.png 后重启。建议使用小写英文、数字、下划线或连字符命名目录。仅安装可信资源，外部人设也会影响模型回复。角色目录不配置接口和凭据。

托盘的「切换角色」与「换装」分别选择角色和服装。初音未来（hatsune）支持默认服装（default）与连帽睡衣（pajamas），胡桃（hutao）的默认服装是往生堂堂主。

```text
assets/<角色>/
  meta.json
  tray_icon.png（可选）
  dialogues.json
  dialogues.en_US.json
  sounds/
    click.wav 或 click_1.wav、click_2.wav 等
    drop.wav 或 drop_1.wav、drop_2.wav 等
  skins/<皮肤>/
    meta.json
    character.png
    actions/
      hover.png、drag.png、sleep.png、sweat.png、walk.png、walk_2.png
```

- `tray_icon.png` 是角色级可选资源，推荐 64×64 透明 PNG。依次检查同角色的外部和内置头像。缺失、损坏或全透明时，从本角色默认皮肤主图、当前皮肤主图依次尝试在内存中裁切临时头像，均不可用时显示渐变圆球。
- `python -m tools.generate_assets --tray-only hutao` 仅生成指定角色头像。可追加 `--crop 0.144 0 0.856 0.52` 指定去除透明边距后的左、上、右、下比例（0 到 1）。不带参数时沿用原有初音 GIF 和头像生成流程。
- 两级 `meta.json` 均使用 `{"name":"显示名称"}`，无效时显示目录名。仅列出主图能解码且有可见像素的皮肤及拥有有效皮肤的角色。隐藏目录、候选区和初音旧版 original 备份不参与菜单。
- 动作依次对应悬停、拖拽、睡觉、流汗、两帧走路。使用透明 PNG，沿用主图画布与脚底锚点。动作失效时使用同皮肤主图，缺少第二步时保留第一步与起伏。初音旧 GIF 和托盘图保留在角色目录一级。
- 源码从项目 assets 读取。打包后优先使用 EXE 同级 assets，重复路径只扫描一次。外部同名皮肤主图有效时整套覆盖，动作不跨层混用。外部主图无效时回退内置同名皮肤。
- 角色共用 `dialogues.json`。单击用 click_lines 数组，scheduled_greetings 按 HH:MM 映射到台词数组。pomodoro_start 可含 {minutes}，pomodoro_end 和 cpu_high 用于休息与高负载提醒。外部台词按字段和时段覆盖，缺项使用同角色内置内容，无可用内容时使用中性提示或跳过问候。
- 聊天人设 system_prompt 为字符串。ai_missing_key、ai_thinking、ai_timeout、ai_auth_error、ai_rate_limit、ai_insufficient_balance、ai_network_error 和 ai_error 可用字符串或数组。缺省使用同角色内置字段或中性提示。
- 音效按点击、落地独立选择外部有效集合，缺失时回退同角色内置集合，否则静音。普通与编号 WAV 一起去重，两条交替，更多时随机避开上一次。正式音效为 44.1 kHz 单声道 16 位 PCM。
- 分别运行 `python -m tools.generate_sounds hatsune` 或 `python -m tools.generate_sounds hutao` 重新生成对应角色音效。不带角色时沿用初音。可追加 `--output 目标目录` 隔离输出。
- current_character、current_skin 保存当前选择，skin_by_character 按角色记忆服装。启动依次尝试保存组合、同角色 default、hatsune/default。最终主图失效时提示错误并启用兜底显示。
- 两种运行方式都读写 `%APPDATA%\DesktopPet\config.json`。首次启动且该文件缺失时，源码版会尝试迁移项目根目录的旧 `config.json`，EXE 会尝试迁移 `%USERPROFILE%\MyCode\DesktopPet\config.json`。旧配置不可用时写入默认设置。AppData 中已有的配置优先。
- 窗口版的资源或配置错误会记录到 `%APPDATA%\DesktopPet\DesktopPet.log`。素材历史备份与预览保存在原始归档仓库，个人设置随用户账号保存在 AppData。


## 提交前检查

- 从 assets/hatsune 或 assets/hutao 的同名 JSON 核对结构。中英文台词保持相同键名和占位符。click_lines 为单击台词列表，scheduled_greetings 使用 HH:MM，pomodoro_start 保留 {minutes}。system_prompt 属于角色层。
- 对照各自皮肤主图检查透明边缘、站立落地线、抓取点与两帧步态。切换服装不能借用另一套动作。预览和历史原图请放仓库外。
- 内置声音沿用 44.1 kHz、单声道、16-bit PCM WAV。先用 `python -m tools.generate_sounds hutao --output .local-tests/sounds` 试听。生成器不指定输出目录时可能覆盖正式文件。头像生成器也会写入正式资源。
- 应用界面翻译保存在 assets/locales/。新增内置素材需同步 build.ps1、tools/macos_build.py 和资源测试。外部素材无需打入安装包。
