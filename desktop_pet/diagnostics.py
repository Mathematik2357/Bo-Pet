"""Opt-in release diagnostics. Uses only an isolated, disposable profile."""
import json
import os
from pathlib import Path
import sys
from time import monotonic
from uuid import uuid4

from PyQt6.QtCore import QEvent, QEventLoop, QPointF, QTimer, Qt, QUrl
from PyQt6.QtGui import QMouseEvent, QEnterEvent, QKeyEvent, QInputMethodEvent
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QSslSocket, QNetworkProxy
from PyQt6.QtWidgets import QApplication

from desktop_pet.ai.ai_security import credential, origin, AIError
from desktop_pet.core.config import CONFIG_PATH, load_config

ROOT = CONFIG_PATH.parent


def record(value):
    with (ROOT / "checks.txt").open("a", encoding="utf8") as stream:
        print(value, file=stream)


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def tls(host):
    record([QSslSocket.supportsSsl(), QSslSocket.availableBackends(), QSslSocket.activeBackend()])
    manager = QNetworkAccessManager()
    req = QNetworkRequest(QUrl("https://" + host + "/"))
    req.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                     QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
    reply = manager.head(req)
    loop = QEventLoop()
    timer = QTimer(loop)
    timer.setSingleShot(True)
    timer.timeout.connect(reply.abort)
    reply.finished.connect(loop.quit)
    timer.timeout.connect(loop.quit)
    timer.start(12000)
    if not reply.isFinished():
        loop.exec()
    if sys.platform == "darwin":
        assert QSslSocket.supportsSsl() and QSslSocket.activeBackend() != "cert-only"
        assert reply.error() == reply.NetworkError.NoError and not reply.sslConfiguration().peerCertificate().isNull()
        assert 200 <= int(reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)) < 400
    record(["HTTPS", host, reply.error().name, reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute),
            reply.sslConfiguration().sessionProtocol().name, not reply.sslConfiguration().peerCertificate().isNull()])


def mouse(p, kind, x=0, y=0):
    point = QPointF(p.rect().center())
    global_pos = QPointF(p.mapToGlobal(p.rect().center())) + QPointF(x, y)
    left = Qt.MouseButton.LeftButton
    none = Qt.MouseButton.NoButton
    QApplication.sendEvent(p, QMouseEvent(kind, point, global_pos, none if kind == QEvent.Type.MouseMove
                                         else left, none if kind == QEvent.Type.MouseButtonRelease else left,
                                         Qt.KeyboardModifier.NoModifier))


def offline(p, tray):
    assert tray.isVisible() and p.isVisible() and p.current_character == "hatsune"
    assert not p.affection and not load_config().api_key_encrypted
    original = tray.icon().pixmap(64, 64).toImage()
    assert not original.isNull()
    menus = {a.text(): a.menu() for a in tray.contextMenu().actions()}
    def choose(menu, key):
        next(a for a in menus[menu].actions() if a.data() == key).trigger()
        assert any(a.data() == key and a.isChecked() for a in menus[menu].actions())

    for role, skin in (("hatsune", "default"), ("hatsune", "pajamas"), ("hutao", "default")):
        if p.current_character != role:
            choose("切换角色", role)
        if p.current_skin != skin:
            choose("换装", skin)
        assert (tray.icon().pixmap(64, 64).toImage() == original) == (role == "hatsune")
        assert (p.current_character, p.current_skin) == (role, skin)
        assert len(p._dialogues.scheduled_greetings) == 24
        assert len({id(p._sprite.frame(k)) for k in "base hover drag sleep sweat walk walk_2".split()}) == 7
        assert not p.grab().isNull()
        record(role + "/" + skin)
    snd = p._sound_effects
    if sys.platform == "darwin":
        assert os.access("/usr/bin/afplay", os.X_OK)
        snd.play("click")
        assert snd._process and snd._process.waitForStarted(3000)
        snd.set_volume(0)
        if snd._process.state() != snd._process.ProcessState.NotRunning:
            assert snd._process.waitForFinished(3000)
        assert snd._pending_path is None
        snd.set_volume(100)
        snd._last_sound.clear()
        record("afplay started and muted, playback not assessed")
    for i in (1, 2, 1, 2):
        snd.play("click")
        assert snd._last_sound["click"].stem == f"click_{i}"
        wait(120)
    for volume in (50, 150, 200, 0, 100):
        p.set_sound_volume(volume)
        wait(120)
    assert len(snd._scaled_paths) == 3
    p.set_sound_enabled(False)
    p.set_sound_enabled(True)
    record("volume")
    choose("切换角色", "hatsune")
    assert p.current_skin == "pajamas"
    if sys.platform == "darwin":
        assert snd._closed and snd._process.state() == snd._process.ProcessState.NotRunning
    area = p._work_area()
    floor = p._floor_y(area)
    p.move(area.center().x(), floor)
    point = QPointF(20, 20)
    QApplication.sendEvent(p, QEnterEvent(point, point, point))
    assert p._display_pose() == "hover"
    E = QEvent.Type
    for _ in range(2):
        mouse(p, E.MouseButtonPress)
        mouse(p, E.MouseButtonRelease)
        if not p.affection and p._bubble_source != "click":
            wait(QApplication.doubleClickInterval() + 130)
            assert p._bubble_source == "click"
    mouse(p, E.MouseButtonDblClick)
    mouse(p, E.MouseButtonRelease)
    assert p.affection == 1 and p._heart.isVisible()
    p._finish_jump()
    p._bubble.dismiss()
    record("hover click double")
    for gravity in (True, False):
        p.set_gravity_enabled(gravity)
        mouse(p, E.MouseButtonPress)
        mouse(p, E.MouseMove, 0, -100)
        assert p._display_pose() == "drag"
        mouse(p, E.MouseButtonRelease)
        if gravity:
            fall = p._fall
            fall.setCurrentTime(int(fall.duration() * .4))
            assert "drop" in p._sound_effects._last_sound
            fall.setCurrentTime(int(fall.duration() * .55))
            assert p.y() < floor
            fall.setCurrentTime(fall.duration())
            assert p.y() == floor
        else:
            assert p.y() < floor and p.y() == load_config().y
    record("gravity")
    p.set_gravity_enabled(True)
    p._fall.setCurrentTime(p._fall.duration())
    p._last_interaction -= p.SLEEP_DELAY + 1
    p._check_sleep()
    assert p._display_pose() == "sleep"
    p.set_auto_sleep_enabled(False)
    for _ in range(64):
        p._maybe_start_walk()
        if p._walk_timer.isActive():
            break
    assert p._walk_timer.isActive()
    p._update_walk_gait(p.WALK_FRAME_SECONDS)
    assert p._display_pose() == "walk_2"
    p._walk_direction = 1
    image = p.grab().toImage()
    p._walk_direction = -1
    assert image != p.grab().toImage()
    p.set_auto_walk_enabled(False)
    p.set_hourly_greeting_enabled(False)
    assert not p._greeting_timer.isActive()
    p.set_hourly_greeting_enabled(True)
    p.start_focus(25)
    assert p._pomodoro._deadline is not None
    p.stop_focus()
    p._set_cpu_load(True)
    assert p._display_pose() == "sweat"
    p._set_cpu_load(False)
    record("sleep walk greeting CPU")


def chat(p, w, settings, tray):
    s = p.chat
    net = s.client
    ai = settings.ai
    open_chat = next(a.trigger for a in tray.contextMenu().actions() if a.text() == "跟我聊天")
    def key(k):
        QApplication.sendEvent(w.input, QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))

    def send(*, observe=None):
        w.input.setPlainText(uuid4().hex)
        key(Qt.Key.Key_Return)
        assert s.pending and w.input.isReadOnly()
        if observe:
            observe(s.pending[0])
        wait(35)

    def finish():
        for _ in range(850):
            if not s.pending:
                break
            wait(20)
        assert not s.pending and not w.input.isReadOnly()

    open_chat()
    QApplication.sendEvent(w.input, QInputMethodEvent("ni", []))
    key(Qt.Key.Key_Return)
    assert not s.pending
    QApplication.sendEvent(w.input, QInputMethodEvent("", []))
    w.input.setPlainText(p.current_character)
    w.button.click()
    assert not s.pending and "设置" in w.status.text()
    settings.show_settings()
    ai.key.setText(uuid4().hex)
    ai.save()
    cfg = load_config()
    assert cfg.api_key_encrypted and credential(cfg, origin(cfg.api_url))[1] == "本机已保存"
    os.environ["DEEPSEEK_API_KEY"] = uuid4().hex
    try:
        credential(cfg, origin("https://example.com/"))
    except AIError:
        pass
    else:
        raise AssertionError
    settings.close()
    os.environ.pop("DEEPSEEK_API_KEY", None)
    record("input mock vault" if sys.platform == "darwin" else "input DPAPI")
    net.local_port = int(os.environ["DESKTOPPET_CHECK_PORT"])
    net.network.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
    send()
    key(Qt.Key.Key_Escape)
    assert not w.isVisible() and s.pending
    assert p.switch_skin("default")
    open_chat()
    assert s.pending and w.input.isReadOnly()
    key(Qt.Key.Key_Escape)
    finish()
    assert not w.isVisible() and len(s.messages()) == 2 and p._bubble_source == "ai"
    open_chat()
    send()
    p._show_rest_reminder()
    finish()
    assert p._queued_ai and p._bubble_source == "rest"
    p._bubble.dismiss()
    assert p._bubble_source == "ai"
    p.toggle_visibility()
    send()
    finish()
    assert not p.isVisible() and len(s.messages()) == 6
    p.toggle_visibility()
    assert not p._bubble.isVisible()
    record("background rest hidden")
    send()
    assert p.switch_character("hutao") and not s.pending and not s.messages()
    assert p.switch_character("hatsune")
    wait(600)
    assert len(s.messages()) == 6
    ai.background.setChecked(False)
    ai.save()
    send()
    key(Qt.Key.Key_Escape)
    assert not s.pending
    open_chat()
    send()
    w.button.click()
    assert not s.pending and w.input.toPlainText()
    send()
    ai.url.setText("https://example.com/")
    ai.key.setText(uuid4().hex)
    ai.save()
    assert not s.pending and load_config().api_key_origin == origin(ai.url.text())
    ai.reset()
    ai.key.setText(uuid4().hex)
    ai.save()
    send()
    s.clear()
    wait(600)
    assert not s.messages()
    record("cancellation")
    seen = set()

    def check_result(expected):
        started = monotonic()
        results = []
        transport = {}
        current = None

        def observe(rid):
            nonlocal current
            assert rid not in seen
            current = rid
            seen.add(rid)
            reply = net.pending[rid][1]

            def capture():
                transport["qt"] = reply.error().name
                transport["http"] = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
                transport["elapsed_ms"] = round((monotonic() - started) * 1000)

            reply.finished.connect(capture)

        def completed(result, warning):
            if result.request_id == current:
                results.append(result.code)

        s.completed.connect(completed)
        try:
            send(observe=observe)
            finish()
        finally:
            s.completed.disconnect(completed)
            record(dict(case=len(seen), expected=expected, actual=results, **transport))
        assert current and len(results) == 1 and "qt" in transport
        if expected == "network":
            assert transport["http"] == 200 and transport["qt"] != "NoError"
        if expected != "legacy-probe":
            assert results == [expected], expected

    for code in ("auth", "auth", "balance", "rate", "server", "json", "response", "timeout"):
        check_result(code)
        assert not s.messages()
    port = net.local_port
    try:
        net.local_port = int(os.environ["DESKTOPPET_DISCONNECT_PORT"])
        check_result("network")
        assert not s.messages()
        # Source-only comparison with the previous non-listening socket.
        # The controlled network assertion above is mandatory on every run.
        if "DESKTOPPET_LEGACY_PROBE_PORT" in os.environ:
            net.local_port = int(os.environ["DESKTOPPET_LEGACY_PROBE_PORT"])
            check_result("legacy-probe")
            assert not s.messages()
    finally:
        net.local_port = port
    epoch = s.history.snapshot(s.role)[1]
    from desktop_pet.ai.chat_session import identity
    scope = identity(load_config())
    for _ in range(250):
        s.history.append(s.role, uuid4().hex, uuid4().hex, epoch, scope)
    check_result("ok")
    assert len(s.messages()) == 500
    assert p.switch_character("hutao") and not s.messages()
    check_result("ok")
    assert len(s.messages()) == 2
    record("context history")
    send()


def candidate(app, p, settings, tray, phase):
    from desktop_pet.services.quick_launch import entry
    from desktop_pet.core.i18n import language
    from desktop_pet.ai.ai_providers import plan
    q = settings.quick
    if phase == "clean":
        assert not q.items
        q.commit([entry("folder", str(ROOT), "Unicode 测试")], 0)
    assert len(q.items) == 1
    observed = []
    q.opener = lambda kind, target: observed.append((kind, target)) or True
    settings.locale_box.setCurrentIndex(1)
    assert load_config().language == "en_US"
    assert len(p._dialogues.scheduled_greetings) == 24
    assert "English" in settings.locale_box.currentText()
    for menu, _ in q.menus:
        assert menu.actions()[-1].text() == "Manage Quick Launch…"
        menu.actions()[0].trigger()
    assert len(q.menus) == (3 if sys.platform == "darwin" else 2)
    assert observed == [("folder", ROOT)] * len(q.menus)
    ai = settings.ai
    ai.provider.setCurrentIndex(ai.provider.findData("openai"))
    assert "max_completion_tokens" in plan(ai.draft())[0]
    ai.reload()
    settings.locale_box.setCurrentIndex(0)
    assert language.code == "zh_CN"
    record("localized menus, persisted shortcut, mock launch and AI model")
    if sys.platform == "darwin":
        from desktop_pet.platforms.macos.macos_ui import _space_bridge
        assert len(app.desktop_menu.actions()[0].menu().actions()) == 9
        assert not settings.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
        p.start_focus(25)
        wait(100)
        for widget in p.spaces.windows:
            assert widget.isVisible()
            flags, shadow = _space_bridge()(int(widget.winId()), inspect_only=True)
            if widget is p:
                assert not shadow and p.windowFlags() & Qt.WindowType.NoDropShadowWindowHint
            assert flags & 1 and not flags & 2
        p.stop_focus()
        p._bubble.dismiss()
        record("Cocoa Spaces readback, menu and window level")


def run(app, p, w, settings, tray, phase):
    try:
        p._cpu_monitor.stop()
        assert len(p.context_menu.actions()) == len(tray.contextMenu().actions()) == 9
        assert not hasattr(w, "work") and not {"workspace","agent_backend"}.intersection(sys.modules)
        if phase == "clean":
            for win in (w, settings):
                win.show()
                for width, height in ((380,420),(520,520)):
                    win.resize(width,height)
                    wait(60)
                    assert win.isVisible() and not win.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
                    if win is w:
                        assert win.rect().contains(win.button.mapTo(win,win.button.rect().bottomRight()))
                    else:
                        assert win.quick_tab.widgetResizable()
                win.hide()
            record("window sizes, menus and module isolation")
        if sys.platform == "darwin":
            # Only reachable from main's isolated --self-check with a mock AI client.
            assert p.chat.client.mock and os.environ.get("DESKTOPPET_DATA_DIR")
            from desktop_pet.core.config import GREETING_PATH, HISTORY_DIR, LOG_PATH
            from desktop_pet.core.dialogues import claim_hourly_greeting
            from desktop_pet.platforms.macos import macos_keychain
            vault = {}

            def fake_item(operation, account, secret=None):
                if operation == "add":
                    vault[account] = secret
                elif operation == "delete":
                    vault.pop(account, None)
                elif operation == "read" and account in vault:
                    return vault[account]
                else:
                    raise OSError

            macos_keychain.item = fake_item
            assert app.platformName() == "cocoa"
            assert all(widget.testAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
                       for widget in (p, p._heart, p._bubble, p._pomodoro._countdown))
            assert p.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            assert all(path.parent == ROOT for path in (GREETING_PATH, HISTORY_DIR, LOG_PATH))
            assert claim_hourly_greeting(GREETING_PATH, "2000-01-01", "01:00") == (phase == "clean")
            record("cocoa overlays isolated SQLite")

        if phase in ("clean", "restart"):
            candidate(app, p, settings, tray, phase)
        if phase == "clean":
            tls("www.python.org")
            tls("pypi.org")
            offline(p, tray)
            chat(p, w, settings, tray)
        elif phase == "restart":
            cfg = load_config()
            assert not cfg.ai_background_reply_enabled and cfg.affection == 1
            if sys.platform == "darwin":
                # The in-memory test vault deliberately does not survive restart.
                assert cfg.api_key_encrypted.startswith("keychain:v1:")
                try:
                    credential(cfg, origin(cfg.api_url))
                except AIError as exc:
                    assert exc.code == "keychain"
                else:
                    raise AssertionError
                record("offline after vault denial")
            else:
                assert credential(cfg, origin(cfg.api_url))[1] == "本机已保存"
            assert p.current_character == "hutao" and len(p.chat.messages()) == 2
            w.open_chat()
            assert w.view.toPlainText()
            p.chat.clear()
            assert p.switch_character("hatsune") and len(p.chat.messages()) == 500
            assert p.switch_character("hutao")
        elif phase == "extension":
            from desktop_pet.core.dialogues import DEFAULT_PROMPT
            from desktop_pet.core.resource_paths import get_resource_path
            cfg = load_config()
            assert p.switch_character("hatsune")
            assert p.switch_skin("default")
            # Windows runners can refer to the same directory through a short path.
            external_skin = Path(sys.executable).resolve().parent / "assets/hatsune/skins/default"
            assert p._sprite.directory.samefile(external_skin), (
                f"Expected external skin {external_skin}, got {p._sprite.directory}"
            )
            assert p._sprite.frame("hover") is p._sprite.base
            assert p._sprite.frame("walk") is p._sprite.frame("walk_2") is not p._sprite.base
            assert p._dialogues.system_prompt != DEFAULT_PROMPT and p._sound_effects._choose_sound("click")
            assert p.switch_skin("pajamas")
            bundled_skin = get_resource_path("assets/hatsune/skins/pajamas")
            assert p._sprite.directory.samefile(bundled_skin), (
                f"Expected bundled skin {bundled_skin}, got {p._sprite.directory}"
            )
            role = next(k for k in p.catalog.characters if k not in ("hatsune", "hutao"))
            assert p.switch_character(role) and p._dialogues.system_prompt == DEFAULT_PROMPT
            assert not p.chat.messages() and not tray.icon().isNull()
            p.chat.history.append(role, uuid4().hex, uuid4().hex, "")
            updated = load_config()
            assert (updated.api_url, updated.model, updated.api_key_encrypted) == (
                cfg.api_url, cfg.model, cfg.api_key_encrypted)
        elif phase == "restore":
            assert (p.current_character, p.current_skin) == ("hatsune", "default")
        if sys.platform == "darwin":
            p._sound_effects.play("drop")

        def stopped():
            if sys.platform == "darwin":
                snd = p._sound_effects
                if not snd._closed or snd._scaled_paths or (snd._process and
                        snd._process.state() != snd._process.ProcessState.NotRunning):
                    record("audio shutdown failed")
                    return
            record("shutdown OK" if not p.chat.pending and not p.chat.client.pending else "shutdown failed")
        app.aboutToQuit.connect(stopped)
        record(phase + " OK")
        next(a.trigger for a in tray.contextMenu().actions() if a.text() == "退出")()
    except Exception as exc:
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        record([phase, type(exc).__name__, tb.tb_lineno])
        app.exit(1)
