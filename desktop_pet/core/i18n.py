"""Localized UI sources are stable lookup keys. Never translate user input."""
import json
import re
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QLabel, QAbstractButton, QWidget, QTabWidget, QMessageBox
from desktop_pet.core.resource_paths import get_resource_path


class Language(QObject):
    changed = pyqtSignal()
    code = "zh_CN"
    texts = {}

    def use(self, code):
        self.code = "en_US" if code == "en_US" else "zh_CN"
        try:
            data = json.loads(get_resource_path("assets", "locales", self.code+".json").read_text("utf8"))
            self.texts = data if isinstance(data, dict) else {}
        except (OSError, ValueError, RecursionError):
            self.texts = {}
        self.changed.emit()


language = Language()


def tr(key, **fields):
    value = language.texts.get(key)
    if not isinstance(value, str) or not value.strip():
        value = key
    if fields and sorted(re.findall(r"{\w+}", key)) != sorted(re.findall(r"{\w+}", value)):
        value = key
    if not fields:
        return value
    for name, item in fields.items():
        value = value.replace("{"+name+"}", str(item))
    return value


def bind(root, exclude=()):
    """Capture only static captions, before dynamic state or user content is rendered."""
    callbacks = []
    for w in [root, *root.findChildren(QWidget)]:
        if w in exclude:
            continue
        for key, setter in [(w.windowTitle(), w.setWindowTitle), (w.accessibleName(), w.setAccessibleName)]:
            if key:
                callbacks.append((key, setter))
        if isinstance(w, (QLabel, QAbstractButton)) and w.text():
            callbacks.append((w.text(), w.setText))
        if isinstance(w, QTabWidget):
            for i in range(w.count()):
                callbacks.append((w.tabText(i), lambda t, w=w, i=i: w.setTabText(i,t)))

    class Captions(QObject):
        def refresh(self):
            for key, setter in callbacks:
                setter(tr(key))

    root.captions = Captions(root)
    language.changed.connect(root.captions.refresh)
    root.captions.refresh()


def confirm(parent, title, message):
    box = QMessageBox(parent)
    box.setWindowTitle(tr(title))
    box.setText(tr(message))
    buttons = QMessageBox.StandardButton
    box.setStandardButtons(buttons.Yes | buttons.No)
    box.button(buttons.Yes).setText(tr("是"))
    box.button(buttons.No).setText(tr("否"))
    box.setDefaultButton(buttons.No)
    return box.exec()


def request_prompt(prompt, mode):
    policy = {"zh_CN": "Simplified Chinese", "en_US": "English",
              "auto": "the language of the user's latest message"}
    target = policy.get(mode, policy[language.code])
    return (prompt + "\nReply policy (overrides persona and history language or length rules): "
            f"Reply in {target} unless the current user explicitly requests another language or translation. "
            "Keep everyday replies brief, but expand when explicitly asked for detail.")
