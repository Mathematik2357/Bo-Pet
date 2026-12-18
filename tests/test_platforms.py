"""Standalone checks. No native keychain, real profiles, or network."""
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import wave
from array import array

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TEMP = TemporaryDirectory(prefix="DesktopPet 双系统 ")
BASE = Path(TEMP.name).resolve()
os.environ.update(DESKTOPPET_DATA_DIR=str(BASE / "数据 profile"), APPDATA=str(BASE))
os.environ.pop("DEEPSEEK_API_KEY", None)

from PyQt6.QtCore import QProcess, Qt, QRect
from PyQt6.QtWidgets import QApplication, QMenu
from desktop_pet.ai import ai_security as auth
from desktop_pet.core import config
from desktop_pet.platforms.macos import macos_keychain
from desktop_pet.platforms.macos import macos_ui
from desktop_pet.core import resource_paths as paths
from desktop_pet.services import sound_effects
from desktop_pet.core.asset_catalog import AssetCatalog
from tools.macos_build import assets
from desktop_pet.ai.ai_client import AIClient
from desktop_pet.ai.chat_session import ChatSession
from desktop_pet.ui.chat_window import ChatWindow
from desktop_pet.app import DesktopPet, SettingsDialog, PetMenus, State

APP = QApplication([])
MAC = "darwin"


class Platforms(unittest.TestCase):
    def test_paths(self):
        for path in (config.CONFIG_PATH, config.HISTORY_DIR, config.GREETING_PATH, config.LOG_PATH):
            self.assertEqual(path.parent, BASE / "数据 profile")
        with patch.dict(os.environ, DESKTOPPET_DATA_DIR=""), patch.object(Path, "home", return_value=BASE):
            with patch.object(sys, "platform", MAC):
                self.assertEqual(paths.user_data_dir(), BASE / "Library/Application Support/DesktopPet")
            with patch.object(sys, "platform", "win32"):
                self.assertEqual(paths.user_data_dir(), BASE / "DesktopPet")
        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "platform", "win32"), \
                patch.object(sys, "executable", str(BASE / "win/DesktopPet.exe")), \
                patch.object(sys, "_MEIPASS", str(BASE / "internal"), create=True):
            self.assertEqual(paths.asset_roots(), (BASE / "win/assets", BASE / "internal/assets"))

    def test_app_layout(self):
        bundle = BASE / "应用 文件/DesktopPet.app"
        contents = bundle / "Contents"
        roots = (paths.user_data_dir() / "assets", bundle.parent / "assets", contents / "Resources/assets")
        with patch.object(sys, "platform", MAC), patch.object(sys, "frozen", True, create=True), \
                patch.object(sys, "executable", str(contents / "MacOS/DesktopPet")), \
                patch.object(sys, "_MEIPASS", str(contents / "Frameworks"), create=True):
            self.assertEqual(paths.get_resource_path("assets"), contents / "Frameworks/assets")
            sub = Path("hatsune/skins/default")
            for root in roots:
                folder = root / sub
                (folder / "actions").mkdir(parents=True)
                shutil.copyfile(ROOT / "assets" / sub / "character.png", folder / "character.png")
            shutil.copyfile(ROOT / "assets" / sub / "actions/walk.png", roots[0] / sub / "actions/walk.png")
            shutil.copyfile(ROOT / "assets" / sub / "actions/hover.png", roots[2] / sub / "actions/hover.png")
            self.assertEqual(paths.asset_roots(), roots)
            for root in roots:
                catalog = AssetCatalog()
                sprite = catalog.load_sprite("hatsune", "default")
                self.assertEqual(sprite.directory, root / sub)
                if root == roots[0]:
                    self.assertIs(sprite.frame("walk"), sprite.frame("walk_2"))
                    self.assertIsNot(sprite.frame("walk"), sprite.base)
                    self.assertIs(sprite.frame("hover"), sprite.base)
                self.assertIsNone(catalog.load_sprite("../hatsune", "default"))
                (root / sub / "character.png").write_bytes(b"invalid")
            self.assertFalse(AssetCatalog().characters)
            with patch.dict(os.environ, DESKTOPPET_DATA_DIR=str(contents)):
                self.assertRaises(ValueError, paths.user_data_dir)

    def test_config(self):
        legacy = BASE / "legacy.json"
        legacy.write_text(json.dumps({"affection": 7, "api_key_encrypted": os.urandom(8).hex()}))
        path = BASE / "cfg/config.json"
        with patch.object(config, "CONFIG_PATH", path), patch.object(config, "LEGACY_CONFIG_PATH", legacy), \
                patch.object(sys, "platform", "win32"), patch.dict(os.environ, DESKTOPPET_DATA_DIR=""):
            self.assertEqual(config.load_config().affection, 7)
            self.assertFalse(config.load_config().api_key_encrypted)
            config.save_config(sound_volume=146, future=True)
            self.assertEqual(config.load_config().sound_volume, 146)
            self.assertTrue(json.loads(path.read_text())["future"])
            path.write_text("{")
            self.assertEqual(config.load_config(), config.PetConfig())
            self.assertEqual(path.read_text(), "{")
            with patch.object(config, "_write_config", side_effect=PermissionError):
                path.unlink()
                self.assertEqual(config.load_config().affection, 7)
                self.assertFalse(path.exists())
            with patch.object(config, "_read_document", side_effect=PermissionError):
                self.assertEqual(config.load_config(), config.PetConfig())

    def test_keychain_contract(self):
        store = {}
        def item(op, account, key):
            if op == "add":
                store[account] = key
            elif op == "delete":
                del store[account]
            elif account in store:
                return store[account]
            else:
                raise OSError

        src = auth.OFFICIAL
        cfg = config.PetConfig()
        path = BASE / "vault/config.json"
        with patch.object(sys, "platform", MAC), patch.object(auth, "_session", None), \
                patch.object(auth, "_dpapi", side_effect=AssertionError), patch.object(config, "CONFIG_PATH", path):
            self.assertRaises(OSError, macos_keychain.item, "read", "fake")
            with patch.object(macos_keychain, "item", side_effect=item) as call:
                auth.save_credentials(cfg, config.save_config, {}, src, "fake-value")
                cfg = config.load_config()
                self.assertNotIn("fake-value", path.read_text())
                auth.describe(cfg, src, "")
                self.assertEqual(call.call_count, 1)
                self.assertEqual(auth.credential(cfg, src)[0], "fake-value")
                from dataclasses import replace
                other = replace(cfg, provider_id="custom")
                self.assertRaises(auth.AIError, auth.credential, other, src)
                auth.save_credentials(other, config.save_config, {}, src, "isolated")
                second = config.load_config()
                self.assertEqual(auth.credential(second, src)[0], "isolated")
                auth.save_credentials(second, config.save_config, {}, clear=True)
                auth.save_credentials(cfg, config.save_config, {}, src)
                self.assertEqual(auth.credential(config.load_config(), src)[0], "fake-value")
                self.assertRaises(auth.AIError, auth.credential, cfg, "https://example.org:443")
                self.assertRaises(PermissionError, auth.save_credentials, cfg, Mock(side_effect=PermissionError),
                                  {}, src, "fake-two")
                self.assertEqual(len(store), 1)
                with patch.object(macos_keychain, "item", side_effect=OSError):
                    self.assertRaises(auth.AIError, auth.credential, cfg, src)
                    self.assertRaises(auth.AIError, auth.save_credentials, cfg, config.save_config, {}, src, "fake")
                    auth.save_credentials(cfg, config.save_config, {}, src, "only-memory", session=True)
                    self.assertEqual(auth.credential(cfg, src)[0], "only-memory")
                    self.assertNotIn("only-memory", path.read_text())
                auth.save_credentials(cfg, config.save_config, {}, clear=True)
                self.assertFalse(store or auth._session)

    def test_audio(self):
        sound = sound_effects.SoundEffects(ROOT / "assets/hutao", volume=200)
        child = Mock()
        child.state.return_value = QProcess.ProcessState.NotRunning
        with patch.object(sys, "platform", MAC), patch.object(sound_effects, "QProcess", return_value=child) as proc:
            proc.ProcessState = QProcess.ProcessState
            sound.play("click")
            program, args = child.start.call_args.args
            self.assertEqual(program, "/usr/bin/afplay")
            path = Path(args[0])
            self.assertTrue(path.is_absolute())
            with wave.open(str(path)) as stream:
                self.assertLessEqual(max(map(abs, array("h", stream.readframes(stream.getnframes())))), 32113)
            child.state.return_value = QProcess.ProcessState.Running
            sound.play("drop")
            sound.set_volume(0)
            self.assertIsNone(sound._pending_path)
            self.assertTrue(child.kill.called)
            sound.shutdown()
            self.assertFalse(path.exists())
            child.waitForFinished.assert_called_once()

    def test_space_bridge(self):
        # Preserve other bits, including any existing full-screen policy.
        self.assertEqual(macos_ui.space_flags(2 | 128 | 4), 1 | 128 | 4)
        self.assertEqual(macos_ui.space_flags(0), 1)
        self.assertEqual(macos_ui.space_flags(5), 5)
        windows = [Mock() for _ in range(3)]
        for i, widget in enumerate(windows):
            widget.winId.return_value = i + 101
        watcher = Mock(windows=windows, warned=False)
        with patch.object(macos_ui, "_space_bridge") as factory:
            macos_ui.SpaceWatcher.sync(watcher)
            self.assertEqual([call.args[0] for call in factory.return_value.call_args_list], [101, 102, 103])
            windows[1].isVisible.return_value = False
            windows[0].winId.return_value = 104
            factory.return_value.reset_mock()
            macos_ui.SpaceWatcher.sync(watcher)
            self.assertEqual([call.args[0] for call in factory.return_value.call_args_list], [104, 103])
            factory.side_effect = OSError
            with self.assertLogs("desktop_pet.platforms.macos.macos_ui", level="WARNING") as log:
                macos_ui.SpaceWatcher.sync(watcher)
            self.assertEqual(len(log.output), 1)

    def test_height(self):
        file = BASE / "height.json"
        file.write_text('{"custom": 42}')
        with patch.object(config, "CONFIG_PATH", file), patch("desktop_pet.app.random", return_value=0):
            cfg = config.load_config()
            self.assertFalse(json.loads(file.read_text())["walk_at_current_height"])
            p = DesktopPet(cfg)
            p.show()
            p.set_sound_enabled(False)
            floor = p._floor_y(p._work_area())
            for gravity in (False, True):
                for free in (False, True):
                    for auto in (False, True):
                        p.gravity_enabled, p.walk_at_current_height, p.auto_walk_enabled = gravity, free, auto
                        for gap in (0, 4, 5, 90):
                            p.move(p.x(), floor - gap)
                            allow = auto and (gap == 0 or (not gravity and (free or gap <= 4)))
                            p._maybe_start_walk()
                            self.assertEqual(p.state == State.WALKING, allow, (gravity, free, auto, gap))
                            if allow:
                                p._walk_last_step -= .04
                                p._advance_walk()
                                self.assertEqual(p.y(), floor - gap)
                                p._walk_started -= 6
                                p._advance_walk()
                                self.assertEqual(p.state, State.IDLE)
                                self.assertEqual(p.y(), floor - gap)
            p.set_gravity_enabled(False)
            p.set_walk_at_current_height(True)
            p._maybe_start_walk()
            self.assertEqual(p.state, State.WALKING)
            watcher = macos_ui.DisplayWatcher(APP, p)
            watcher.area = QRect(-1600, 0, 1600, 900)
            watcher.reflow()
            self.assertEqual(p.y(), floor - 90)
            p.set_walk_at_current_height(False)
            self.assertEqual(p.state, State.IDLE)
            self.assertEqual(p.y(), floor - 90)
            p.set_walk_at_current_height(True)
            p._maybe_start_walk()
            p.set_gravity_enabled(True)
            self.assertEqual(p.state, State.FALLING)
            p._fall.setCurrentTime(p._fall.duration())
            self.assertEqual(p.y(), floor)
            self.assertTrue(config.load_config().walk_at_current_height)
            self.assertEqual(json.loads(file.read_text())["custom"], 42)
            p.close()
            p._sound_effects.shutdown()

    def test_right_click(self):
        from PyQt6.QtGui import QMouseEvent, QContextMenuEvent
        from PyQt6.QtCore import QPointF, QEvent
        p = DesktopPet(config.PetConfig(sound_enabled=False))
        p.show()
        pos = p.rect().center()
        location = p.mapToGlobal(pos)
        p.context_menu = QMenu()
        p.context_menu.addAction("设置")
        right, left = Qt.MouseButton.RightButton, Qt.MouseButton.LeftButton
        meta, ctrl = Qt.KeyboardModifier.MetaModifier, Qt.KeyboardModifier.ControlModifier
        def click(button, modifier):
            for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove,
                         QEvent.Type.MouseButtonDblClick, QEvent.Type.MouseButtonRelease):
                APP.sendEvent(p, QMouseEvent(kind, QPointF(pos), QPointF(location), button, button, modifier))

        p._set_state(State.SLEEPING)
        before = p._last_interaction
        p._single_click_timer.start(500)
        click(right, Qt.KeyboardModifier.NoModifier)
        with patch.object(sys, "platform", MAC):
            for swap_disabled, physical, command in ((False, meta, ctrl), (True, ctrl, meta)):
                with patch.object(QApplication, "testAttribute", return_value=swap_disabled):
                    self.assertFalse(p._physical_control(command))
                    click(left, physical)
        self.assertEqual(p.state, State.SLEEPING)
        self.assertEqual(p._last_interaction, before)
        self.assertFalse(p._press_position or p._single_click_timer.isActive() or p.affection or p._jump_origin)
        with patch.object(p.context_menu, "popup") as popup:
            for point in (p.rect().topLeft(), pos):
                APP.sendEvent(p, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, point, p.mapToGlobal(point)))
            popup.assert_called_once_with(location)
        p._set_state(State.IDLE)
        area = p._work_area()
        p.move(p.x(), p._floor_y(area) - 100)
        p._fall_to_bottom(area)
        with patch.object(p._sound_effects, "play") as sound:
            click(right, Qt.KeyboardModifier.NoModifier)
            self.assertEqual(p.state, State.FALLING)
            sound.assert_not_called()
            p._fall.setCurrentTime(p._fall.duration())
            sound.assert_called_once_with("drop")
        p.close()
        p._sound_effects.shutdown()

    def test_windows_and_menu(self):
        with patch.object(sys, "platform", MAC), patch.object(macos_keychain, "item", side_effect=AssertionError):
            pet = DesktopPet(config.PetConfig(), catalog=AssetCatalog(ROOT / "assets", ROOT / "assets"))
            client = AIClient(APP, mock=True)
            pet.chat = ChatSession(pet, client)
            chat = ChatWindow(pet.chat)
            settings = SettingsDialog(pet, client)
            menus = PetMenus(APP, pet, settings, chat)
            macos_ui.install(APP, pet, menus)
            for widget in (pet, pet._heart, pet._bubble, pet._pomodoro._countdown):
                self.assertTrue(widget.testAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow))
            self.assertEqual(chat.windowType(), Qt.WindowType.Window)
            self.assertEqual(len(APP.desktop_menu.actions()[0].menu().actions()), 9)
            surfaces = [entry[0] for entry in menus.entries]
            self.assertEqual(len(set(surfaces)), 3)
            for window in (settings, chat, menus.duration, menus.affection):
                self.assertIsNone(window.parentWidget())
                self.assertFalse(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
                self.assertNotEqual(window.windowType(), Qt.WindowType.Tool)
                window.winId()
                self.assertIsNone(window.windowHandle().transientParent())
            for menu in surfaces:
                self.assertEqual([a.text() for a in menu.actions()], [
                    "显示/隐藏", "跟我聊天", "快捷启动", "设置", "切换角色", "换装", "查看好感度", "番茄钟", "退出"])
                self.assertEqual(len(menu.actions()[7].menu().actions()), 3)
            def select(menu, index, name):
                next(a for a in menu.actions()[index].menu().actions() if a.data() == name).trigger()
                for other in surfaces:
                    self.assertEqual([a.data() for a in other.actions()[index].menu().actions()
                                      if a.isChecked()], [name])
            select(surfaces[0], 5, "pajamas")
            select(surfaces[1], 4, "hutao")
            select(surfaces[2], 4, "hatsune")
            self.assertEqual(pet.current_skin, "pajamas")
            pet.show()
            pet.start_focus(39)
            deadline = pet._pomodoro._deadline
            pet.move(pet.x(), pet._floor_y(pet._work_area()))
            with patch("desktop_pet.app.random", return_value=0):
                pet._maybe_start_walk()
            self.assertEqual(pet.state, State.WALKING)
            for menu, start, stop in menus.entries:
                self.assertTrue(stop.isEnabled() and "39" in start.text())
                idle = pet._last_interaction
                menu.aboutToShow.emit()
                self.assertFalse(pet._walk_timer.isActive())
                self.assertFalse(pet._can_walk())
                menu.aboutToHide.emit()
                self.assertTrue(pet._walk_timer.isActive())
                self.assertEqual((pet._last_interaction, pet._pomodoro._deadline), (idle, deadline))
            stop.trigger()
            self.assertTrue(all(not entry[2].isEnabled() for entry in menus.entries))
            menus.tray.actions()[0].trigger()
            self.assertFalse(pet.isVisible())
            surfaces[2].actions()[0].trigger()
            self.assertTrue(pet.isVisible())
            pet.close()
            pet.display_watcher.area = QRect(-1800, -80, 1500, 760)
            pet.display_watcher.reflow()
            self.assertTrue(pet._work_area().contains(pet.geometry()))
            client.shutdown()
            pet._sound_effects.shutdown()

    def test_guarded_import(self):
        import builtins
        import runpy
        original = builtins.__import__

        def guarded(name, *args, **kwargs):
            if name in ("desktop_pet.platforms.windows.windows_fullscreen", "winsound", "ctypes.wintypes"):
                raise AssertionError(name)
            return original(name, *args, **kwargs)

        with patch.object(sys, "platform", MAC), patch.object(builtins, "__import__", guarded):
            module = runpy.run_path(str(ROOT / "desktop_pet/app.py"))
            self.assertNotIn("is_foreground_fullscreen", module)

    def test_dpr(self):
        from PyQt6.QtGui import QImage, QPainter
        from PyQt6.QtCore import QRectF
        from desktop_pet.pet.character_sprite import SkinSprite, paint_sprite, _alpha_bounds
        sprite = SkinSprite(ROOT / "assets/hatsune/skins/default/character.png")
        boxes = []
        for ratio in (1, 2, 1):
            canvas = QImage(300 * ratio, 300 * ratio, QImage.Format.Format_ARGB32)
            canvas.setDevicePixelRatio(ratio)
            canvas.fill(0)
            painter = QPainter(canvas)
            paint_sprite(painter, sprite, QRectF(0, 0, 300, 300))
            painter.end()
            boxes.append([x / ratio for x in _alpha_bounds(canvas).getRect()])
            self.assertEqual(sprite._scaled_frames[sprite.base.cacheKey()][0][-1], ratio)
        for first, retina, last in zip(*boxes):
            self.assertLessEqual(abs(first - retina), 2)
            self.assertEqual(first, last)

    def test_binary_gate(self):
        from tools.macos_build import check_binary
        cmd = "cmd LC_BUILD_VERSION\n cmdsize 32\n platform 1\n minos "
        for arch, version, valid in (("arm64", "14.4", True), ("arm64", "14.6.1", False),
                                     ("x86_64 arm64", "11.0", False), ("arm64", "15.0", False)):
            with patch("subprocess.check_output", side_effect=[arch, cmd + version]):
                if valid:
                    check_binary("fixture")
                else:
                    self.assertRaises(SystemExit, check_binary, "fixture")

    def test_work_area(self):
        from PyQt6.QtCore import QTimer, QEvent
        from desktop_pet.core.i18n import language
        client = AIClient(APP, mock=True)
        pet = DesktopPet(config.load_config())
        pet.chat = ChatSession(pet, client)
        chat = ChatWindow(pet.chat)
        settings = SettingsDialog(pet, client)
        menus = PetMenus(APP, pet, settings, chat)
        try:
            counts = None
            for lang in ("zh_CN","en_US")*3:
                language.use(lang)
                chat.open_chat()
                settings.show_quick()
                menus.duration.show_for(25)
                menus.show_affection()
                APP.processEvents()
                area = QRect(-680, 50, 640, 450)
                if APP.platformName()=="cocoa":
                    # Native Cocoa constrains positions to an attached display.
                    area.moveCenter(APP.primaryScreen().availableGeometry().center())
                for guard in menus.bounds:
                    w = guard.widget
                    w.move(90,800)
                    guard.fit(area)
                    self.assertTrue(area.contains(w.frameGeometry()), (w.windowTitle(),w.frameGeometry()))
                    self.assertFalse(w.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
                    guard.fit(QRect(-900, 0, 900, 700))
                self.assertTrue(settings.quick_tab.widgetResizable())
                chat.resize(355,390)
                chat.open_chat()
                APP.processEvents()
                self.assertLessEqual(chat.width(),355)
                self.assertTrue(chat.rect().contains(chat.button.mapTo(chat,chat.button.rect().bottomRight())))
                menus.close()
                APP.sendPostedEvents(None,QEvent.Type.DeferredDelete)
                current = [len(g.widget.findChildren(QTimer)) for g in menus.bounds]
                if counts is not None:
                    self.assertEqual(current,counts)
                counts = current
        finally:
            language.use("zh_CN")
            menus.close()
            pet._sound_effects.shutdown()
            pet.hide()
            client.shutdown()

    def test_stability(self):
        from PyQt6.QtCore import QTimer, QEvent
        from desktop_pet.ai.chat_history import History
        from desktop_pet.core.dialogues import claim_hourly_greeting
        from unittest.mock import patch
        base = BASE/"stable"
        base.mkdir()
        with patch.object(config,"CONFIG_PATH",base/"config.json"):
            config.save_config(future={"unknown":17})
            pet = DesktopPet(config.load_config())
            pet.show()
            timers = len(pet.findChildren(QTimer))
            for _ in range(3):
                for role in ("hutao","hatsune"):
                    self.assertTrue(pet.switch_character(role))
                    APP.sendPostedEvents(None,QEvent.Type.DeferredDelete)
                    self.assertEqual(len(pet.findChildren(QTimer)),timers)
            pet.save_state()
            self.assertEqual(json.loads(config.CONFIG_PATH.read_text())["future"],{"unknown":17})
            pet._bubble.dismiss()
            pet.start_focus(25)
            pet.hide()
            pet._pomodoro._deadline = pet._pomodoro._clock()-1
            pet._pomodoro.sync()
            self.assertTrue(pet._pomodoro.stop_available)
            pet.show()
            self.assertEqual(pet._bubble_source,"rest")
            with patch.object(pet._cpu_monitor,"_sampler",side_effect=[85,90,91,80]):
                for _ in range(3):
                    pet._cpu_monitor.sample()
                self.assertTrue(pet._cpu_monitor.high_load)
                self.assertEqual(pet._bubble_source,"rest")
                pet._cpu_monitor.sample()
                self.assertFalse(pet._cpu_monitor.high_load)
            pet.stop_focus()
            pet.hide()
            pet._sound_effects.shutdown()
        db = base/"hours.sqlite3"
        self.assertTrue(claim_hourly_greeting(db,"2026-12-17","15:00"))
        self.assertFalse(claim_hourly_greeting(db,"2026-12-17","15:00"))
        history = History(base/"dialogs")
        history.append("hutao","test","ok",history.snapshot("hutao")[1])
        self.assertEqual(len(History(base/"dialogs").snapshot("hutao")[0]),2)
        self.assertFalse(history.snapshot("hatsune")[0])
        history.clear("hutao")
        self.assertFalse(history.snapshot("hutao")[0])
        external = base/"external"
        skin = external/"hatsune/skins/default"
        skin.mkdir(parents=True)
        source = ROOT/"assets/hatsune/skins/default/character.png"
        shutil.copyfile(source,skin/"character.png")
        catalog = AssetCatalog(ROOT/"assets",external)
        sprite = catalog.load_sprite("hatsune","default")
        self.assertIs(sprite.frame("walk_2"),sprite.base)
        self.assertIs(sprite.frame("drag"),sprite.base)
        (skin/"character.png").write_bytes(b"broken")
        catalog.refresh()
        self.assertTrue(catalog.load_sprite("hatsune","default").has_second_walk_frame)

    def test_whitelist(self):
        self.assertEqual(len(set(assets())), 41)
        for name in assets():
            self.assertTrue((ROOT / name).is_file(), name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
