import sys
from dataclasses import replace

from desktop_pet.core.i18n import tr, confirm
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QMessageBox, QPushButton, QWidget)

from desktop_pet.ai.ai_security import AIError, credential, describe, origin, save_credentials, validate
from desktop_pet.ai.ai_providers import PROVIDERS, levels, select
from desktop_pet.core.config import load_config, save_config


class AISettings(QWidget):
    saved = pyqtSignal(bool, bool)

    def __init__(self, client):
        super().__init__()
        self.client = client
        self.request_id = None
        client.finished.connect(self.completed)
        form = QFormLayout(self)
        self.url = QLineEdit()
        self.provider = QComboBox()
        for pid, spec in PROVIDERS.items():
            self.provider.addItem(tr(spec.title), pid)
        self.models = QComboBox()
        self.models.setEditable(True)
        self.models.setCompleter(None)
        self.models.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.model = self.models.lineEdit()
        self.effort = QComboBox()
        self.advanced = QCheckBox("高级设置")
        self.compatibility = QLabel()
        self.compatibility.setWordWrap(True)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.reveal = QCheckBox("显示")
        self.reveal.toggled.connect(lambda visible: self.key.setEchoMode(
            QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password))
        form.addRow("服务商", self.provider)
        form.addRow("模型名称", self.models)
        form.addRow("思考强度", self.effort)
        cost = QLabel("思考强度越高，可能需要更长等待时间并产生更多 API 费用。")
        cost.setWordWrap(True)
        form.addRow(cost)
        form.addRow(self.compatibility)
        form.addRow(self.advanced)
        form.addRow("API 地址", self.url)
        self.advanced.toggled.connect(lambda checked: form.setRowVisible(self.url, checked))
        form.setRowVisible(self.url, False)
        row = QHBoxLayout()
        row.addWidget(self.key)
        row.addWidget(self.reveal)
        form.addRow("API Key", row)
        self.session_only = None
        if sys.platform == "darwin":
            self.session_only = QCheckBox("新输入的密钥仅本次使用（同接口原密钥仍保留）")
            form.addRow(self.session_only)
        self.source = QLabel()
        self.source.setWordWrap(True)
        form.addRow("凭据来源", self.source)
        self.response = QComboBox()
        for code in ("follow_ui", "auto", "zh_CN", "en_US"):
            self.response.addItem("", code)
        form.addRow("AI 回复语言", self.response)
        self.background = QCheckBox("关闭聊天窗口后继续等待回复")
        form.addRow(self.background)
        for text in (
            "开启后，发送消息即可关闭聊天窗口，桌宠收到回复时会通过头顶气泡告诉你。",
            "AI 对话为可选联网功能。聊天记录保存在本机。发送消息时，将当前角色设定、最近最多10轮对话和本次输入发送至所配置的 AI 服务商。API 调用可能产生费用。其他桌宠功能无需联网。",
            "DeepSeek 官方接口支持读取本机 DEEPSEEK_API_KEY。",
        ):
            label = QLabel(text)
            label.setWordWrap(True)
            form.addRow(label)
        for items in (
            (("恢复默认接口与模型", self.reset), ("清除已保存密钥", self.clear_saved)),
            (("保存设置", self.save), ("测试连接", self.test_connection)),
        ):
            row = QHBoxLayout()
            for title, handler in items:
                button = QPushButton(title)
                button.setAutoDefault(False)
                button.clicked.connect(handler)
                row.addWidget(button)
            form.addRow(row)
        self.test_button = button
        self.editors = [w for w in self.findChildren(QWidget)
                        if isinstance(w, (QLineEdit, QCheckBox, QPushButton, QComboBox)) and w is not button]
        self.status_keys = ()
        self.status = QLabel()
        self.status.setWordWrap(True)
        form.addRow(self.status)
        self.bound = None
        self.provider.currentIndexChanged.connect(self.choose)
        self.effort.activated.connect(self.clear_status)
        self.model.textChanged.connect(self.sync_effort)
        self.url.textChanged.connect(self.refresh)
        self.key.textChanged.connect(self.refresh_source)
        for editor in (self.url, self.model, self.key):
            editor.textChanged.connect(self.clear_status)
        self.reload()

    def retranslate(self):
        for i, spec in enumerate(PROVIDERS.values()):
            self.provider.setItemText(i, tr(spec.title))
        self.model.setPlaceholderText(tr("可输入自定义模型 ID"))
        self.sync_effort()
        for i, key in enumerate(("跟随界面", "跟随本轮输入", "简体中文", "English")):
            self.response.setItemText(i, tr(key))
        self.refresh_source()
        self.test_button.setText(tr("取消测试" if self.request_id else "测试连接"))
        self.set_status(*self.status_keys)

    def set_status(self, *keys):
        self.status_keys = keys
        self.status.setText("".join(tr(key) for key in keys))

    def clear_status(self):
        self.set_status()

    def discard(self):
        self.key.setText("")
        self.reveal.setChecked(False)
        if self.request_id:
            self.client.cancel(self.request_id)

    def reload(self):
        self.settings = load_config()
        if self.session_only:
            self.session_only.setChecked(False)
        self.discard()
        self.provider.blockSignals(True)
        self.provider.setCurrentIndex(self.provider.findData(self.settings.provider_id))
        self.provider.blockSignals(False)
        self.choose()
        self.response.setCurrentIndex(self.response.findData(self.settings.ai_response_language))
        self.background.setChecked(self.settings.ai_background_reply_enabled)
        self.clear_status()
        self.refresh()

    def choose(self):
        self.discard()
        pid = self.provider.currentData()
        if self.session_only:
            self.session_only.setChecked(False)
        self.profile = select(self.settings, pid)
        self.fill(self.profile.api_url, self.profile.model, self.profile.effort)

    def fill(self, url, model, effort):
        spec = PROVIDERS[self.provider.currentData()]
        self.models.clear()
        self.models.addItems(spec.models)
        self.model.setText(model)
        self.url.setText(url)
        self.advanced.setChecked(url != spec.url or not url)
        self.refresh()
        self.effort.setCurrentIndex(max(0, self.effort.findData(effort)))

    def sync_effort(self):
        pid = self.provider.currentData()
        url = self.url.text().strip()
        values = levels(pid, url, self.model.text().strip())
        previous = self.effort.currentData()
        self.effort.clear()
        for value in values:
            title = {"off": "关闭思考", "auto": "自动（模型默认）"}.get(value, value.title())
            self.effort.addItem(tr(title), value)
        self.effort.setCurrentIndex(max(0, self.effort.findData(previous)))
        self.effort.setEnabled(len(values) > 1 and not self.request_id)
        hint = tr("兼容模式，仅使用自动档，不发送专属思考参数。") if len(values) == 1 else ""
        if url != PROVIDERS[pid].url:
            hint = tr("自定义来源，凭据独立。") + " " + hint
        self.compatibility.setText(hint)

    def refresh(self):
        try:
            source = origin(self.url.text().strip())
        except AIError:
            source = None
        self.sync_effort()
        if source != self.bound:
            self.bound = source
            self.key.setText("")
            self.reveal.setChecked(False)
        self.refresh_source()

    def refresh_source(self):
        labels = {"missing": "未配置", "typed": "本次输入", "env": "环境变量",
                  "saved": "本机已保存", "vault": "钥匙串（使用时读取）", "session": "仅本次使用"}
        self.source_id = "missing"
        try:
            if self.bound:
                self.source_id = describe(self.profile, self.bound, self.key.text())
            self.source.setText(tr(labels[self.source_id]))
        except AIError as error:
            self.source.setText(tr(str(error)))
        keep = self.source_id in ("saved", "vault", "session")
        self.key.setPlaceholderText(tr("已保存，留空保留" if keep else "输入当前服务的密钥"))

    def reset(self):
        self.discard()
        spec = PROVIDERS[self.provider.currentData()]
        self.fill(spec.url, next(iter(spec.models), ""), spec.levels[0] if spec.levels else "auto")
        self.set_status("已恢复默认接口与模型，点击保存后生效。")

    def clear_saved(self):
        if not self.bound:
            self.set_status("接口地址无效。")
            return
        if confirm(self, "清除密钥", "确定删除本机保存的 API Key？不会修改环境变量。") != QMessageBox.StandardButton.Yes:
            return
        try:
            current = replace(load_config(), provider_id=self.provider.currentData(), api_url=self.url.text().strip())
            warning = save_credentials(current, save_config, {}, self.bound, clear=True)
        except (OSError, ValueError, AIError):
            self.set_status("清除失败，请检查配置文件权限。")
            return
        self.settings = load_config()
        self.profile = select(self.settings, self.provider.currentData())
        self.saved.emit(self.settings.provider_id == current.provider_id, self.settings.ai_background_reply_enabled)
        self.discard()
        self.refresh()
        self.set_status(warning or "已清除本机密钥。",
                        "当前将使用环境变量。" if not warning and self.source_id == "env" else "")

    def draft(self):
        settings = replace(self.profile, effort=self.effort.currentData(), api_url=self.url.text().strip(), model=self.model.text().strip(),
                           ai_response_language=self.response.currentData(), ai_background_reply_enabled=self.background.isChecked())
        validate(settings.api_url, settings.model)
        return settings

    def save(self):
        try:
            draft = self.draft()
            current = load_config()
            if current.credentials != self.settings.credentials or current.profiles != self.settings.profiles:
                raise AIError("changed", "服务商或配置已变化，请重新打开设置。")
            changes = dict(api_url=draft.api_url, model=draft.model,
                           ai_response_language=draft.ai_response_language, ai_background_reply_enabled=draft.ai_background_reply_enabled)
            changed = bool(self.key.text()) or any(getattr(draft, name) != getattr(self.settings, name)
                for name in ("provider_id", "api_url", "model", "effort", "ai_response_language"))
            warning = save_credentials(draft, save_config, changes, self.bound, self.key.text(),
                                       session=bool(self.session_only and self.session_only.isChecked()))
            self.saved.emit(changed, draft.ai_background_reply_enabled)
        except AIError as error:
            self.set_status(str(error))
            return
        except (OSError, ValueError):
            self.set_status("保存失败，请检查配置文件权限。")
            return
        self.reload()
        self.set_status(warning or "设置已保存。",
                        "请为此接口填写密钥后再连接。" if not warning and self.source_id == "missing" else "")

    def test_connection(self):
        if self.request_id:
            self.client.cancel(self.request_id)
            return
        try:
            draft = self.draft()
            typed = self.key.text()
            typed, _ = credential(draft, self.bound, typed)
            if confirm(self, "测试连接", tr("向 {host} 发送一次低预算聊天测试，可能产生费用。继续吗？", host=self.bound + " · " + draft.model)) != QMessageBox.StandardButton.Yes:
                return
            self.request_id = self.client.send(draft, [{"role": "user", "content": "Reply OK"}],
                                               typed=typed, operation="probe")
        except AIError as error:
            self.set_status(str(error))
            return
        for editor in self.editors:
            editor.setEnabled(False)
        self.test_button.setText(tr("取消测试"))
        self.set_status("正在连接…")

    def completed(self, result):
        if result.request_id == self.request_id:
            self.request_id = None
            for editor in self.editors:
                editor.setEnabled(True)
            self.sync_effort()
            self.test_button.setText(tr("测试连接"))
            self.set_status(result.message)
