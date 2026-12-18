"""Run directly in an isolated Python process."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def same(a, b):
    assert type(a) is type(b)
    if isinstance(a, dict):
        assert a.keys() == b.keys(), a.keys() ^ b.keys()
        for k in a:
            same(a[k], b[k])
    elif isinstance(a, list):
        assert len(a) == len(b) > 0
        for x, y in zip(a, b):
            same(x, y)
    else:
        assert b.strip() and re.findall(r"{\w+}", a) == re.findall(r"{\w+}", b)


def check(tmp):
    os.environ["DESKTOPPET_DATA_DIR"] = tmp
    os.environ.pop("DEEPSEEK_API_KEY", None)
    sys.path.insert(0, str(ROOT))
    from desktop_pet.app import QApplication, AIClient, DesktopPet, ChatSession, ChatWindow, PetMenus, SettingsDialog
    from desktop_pet.core.config import load_config
    from desktop_pet.core.i18n import language, request_prompt
    from desktop_pet.core.dialogues import load_role_dialogues

    def read(path):
        return json.loads((ROOT / "assets" / path).read_text("utf-8-sig"))
    same(read("locales/zh_CN.json"), read("locales/en_US.json"))
    for role in ("hatsune", "hutao"):
        d = read(role+"/dialogues.en_US.json")
        same(read(role+"/dialogues.json"), d)
        assert set(d["scheduled_greetings"]) == {f"{n:02}:00" for n in range(24)}
    from PyQt6.QtWidgets import QTabWidget, QLabel, QAbstractButton
    app = QApplication([])
    p = DesktopPet(load_config())
    c = AIClient(app, mock=True)
    p.chat = ChatSession(p, c)
    chat = ChatWindow(p.chat)
    settings = SettingsDialog(p, c)
    menus = PetMenus(app, p, settings, chat)
    menus.build(application=True)
    settings.show_settings()
    chat.open_chat()
    menus.duration.show_for(25)
    menus.show_affection()
    chat.input.setPlainText("原文")
    from datetime import datetime
    from unittest.mock import patch
    p.show()
    p._bubble.dismiss()
    with patch("desktop_pet.app.datetime") as clock, patch.object(p, "_say") as say:
        clock.now.return_value = datetime(2020, 1, 2, 10, 0)
        p._check_hourly_greeting()
        settings.locale_box.setCurrentIndex(1)
        settings.locale_box.setCurrentIndex(0)
        say.assert_called_once()
    p.start_focus(28)
    deadline = p._pomodoro._deadline
    for idx in (1, 0, 1):
        settings.locale_box.setCurrentIndex(idx)
        assert load_config().language == language.code
        assert "28" in p._bubble._text and bool(re.search("[一-鿿]", p._bubble._text)) == (idx==0)
        assert chat.input.toPlainText() == "原文" and deadline == p._pomodoro._deadline
        assert settings.windowTitle() == ("Pet settings" if idx else "桌宠设置")
        assert chat.button.text() == ("Send" if idx else "发送")
        if idx:
            tabs = settings.findChild(QTabWidget)
            for page in range(tabs.count()):
                tabs.setCurrentIndex(page)
                app.processEvents()
                assert tabs.widget(page).widgetResizable()
            for widget in (settings, chat, menus.duration, menus.affection):
                for child in widget.findChildren((QAbstractButton, QLabel)):
                    if child.isVisible() and "界面语言" not in child.text():
                        assert not re.search("[一-鿿]", child.text()), child.text()
            assert settings.ai.models.isEditable()
            assert menus.duration._value.text() == "25 min"
        for menu, start, stop in menus.entries:
            assert menu.actions()[3].text() == ("Settings" if idx else "设置")
            assert "28" in start.text()
            assert len(menu.actions()[5].menu().actions()) == 2
            assert menu.actions()[4].menu().actions()[1].text() == ("Hu Tao" if idx else "胡桃")
        for mode, phrase in [("follow_ui","English" if idx else "Simplified Chinese"),
                             ("auto","latest message"), ("en_US","English"), ("zh_CN","Simplified Chinese")]:
            assert phrase in request_prompt("persona", mode)
    assert p.switch_skin("pajamas") and p.switch_character("hutao")
    assert chat.name.text() == "Hu Tao"
    assert "25 minutes" in p._dialogues.line("pomodoro_start", minutes=25)
    assert load_role_dialogues([]).click_lines == ("Hello!",)
    subprocess.run([sys.executable,"-B","-c","from desktop_pet.core.config import load_config; assert load_config().language=='en_US'"],
                   cwd=ROOT, check=True)
    menus.close()
    p.stop_focus()
    p.hide()
    c.shutdown()
    print("PASS locales, live menus, outfits, focus, reply policies, restart")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(tmp)
