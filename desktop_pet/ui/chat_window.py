"""Reusable chat view. Network ownership stays with ChatSession."""
from desktop_pet.core.i18n import bind, language, tr
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QTimer
from PyQt6.QtGui import QColor, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextOption
from PyQt6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit,
                             QPushButton, QTextEdit, QVBoxLayout, QWidget)

from desktop_pet.ai.ai_security import AIError
from desktop_pet.ai.ai_providers import PROVIDERS
from desktop_pet.ai.chat_session import identity, same_source
from desktop_pet.ai.chat_history import HistoryError
from desktop_pet.core.config import load_config


class Composer(QPlainTextEdit):
    submitted = pyqtSignal()
    composing = False

    def inputMethodEvent(self, event):
        self.composing = bool(event.preeditString())
        super().inputMethodEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.composing:
                QApplication.inputMethod().commit()
                return
            if not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                if not event.isAutoRepeat() and not self.isReadOnly():
                    self.submitted.emit()
                return
        super().keyPressEvent(event)


class ChatWindow(QWidget):
    def __init__(self, session):
        super().__init__(flags=Qt.WindowType.Window)
        self.session = session
        self.pet = session.pet
        self.resize(380, 480)
        self.setMinimumSize(320, 360)
        self.setWindowTitle("跟我聊天")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(9)
        header = QHBoxLayout()
        self.avatar = QLabel()
        self.name = QLabel()
        self.name.setTextFormat(Qt.TextFormat.PlainText)
        self.name.setStyleSheet("font-weight: 600; font-size: 16px")
        self.name.setMinimumWidth(0)
        clear = QPushButton("清空记忆")
        clear.clicked.connect(self.confirm_clear)
        header.addWidget(self.avatar)
        header.addWidget(self.name, 1)
        header.addWidget(clear)
        layout.addLayout(header)

        self.provider_info = QLabel()
        self.provider_info.setTextFormat(Qt.TextFormat.PlainText)
        self.provider_info.setWordWrap(True)
        layout.addWidget(self.provider_info)
        self.view = QTextEdit()
        self.view.setReadOnly(True)
        self.view.setAcceptRichText(False)
        self.view.setUndoRedoEnabled(False)
        self.view.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.view.setStyleSheet("background:#f6f8fb; border:1px solid #d7dfe6; border-radius:8px; padding:5px")
        layout.addWidget(self.view, 1)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.input = Composer()
        self.input.setPlaceholderText("说点什么吧…")
        self.input.setFixedHeight(self.fontMetrics().lineSpacing() * 3 + 16)
        self.input.submitted.connect(self.send)
        layout.addWidget(self.input)
        row = QHBoxLayout()
        self.count = QLabel()
        self.button = QPushButton("发送")
        self.button.setMinimumWidth(74)
        self.button.clicked.connect(self.action)
        row.addWidget(QLabel("Enter 发送 · Shift+Enter 换行"))
        row.addStretch()
        row.addWidget(self.count)
        row.addWidget(self.button)
        layout.addLayout(row)
        self.input.textChanged.connect(self.update_controls)
        self.temporary = []
        self.feedback = ""
        self.saved_count = 0
        self.pet.character_changed.connect(self.reset_role)
        session.completed.connect(self.completed)
        session.cancelled.connect(self.cancelled)
        bind(self, (self.button, self.status))
        language.changed.connect(self.retranslate)
        self.retranslate()

    def retranslate(self):
        self.input.setPlaceholderText(tr("说点什么吧…"))
        role = self.pet.catalog.characters.get(self.session.role)
        self.name.setText(tr(role.name) if role else self.session.role)
        self.update_controls()
        if self.isVisible():
            self.render()

    def set_identity(self, icon):
        role = self.pet.catalog.characters.get(self.session.role)
        self.name.setText(tr(role.name) if role else self.session.role)
        self.avatar.setPixmap(icon.pixmap(QSize(36, 36), self.devicePixelRatioF()))

    def reset_role(self):
        self.input.clear()
        self.input.composing = False
        self.input.document().clearUndoRedoStacks()
        self.temporary.clear()
        self.feedback = ""
        self.view.clear()
        self.retranslate()

    def open_chat(self):
        if not self.isVisible():
            self.render()
        self.showNormal()
        QTimer.singleShot(0, self.view.ensureCursorVisible)
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    def render(self):
        try:
            messages = self.session.messages()
        except HistoryError as error:
            messages = []
            self.feedback = str(error)
        cfg = load_config()
        title = tr(PROVIDERS[cfg.provider_id].title) + " · " + cfg.model
        try:
            scope = identity(cfg)
            if messages and len(same_source(messages, scope)) != len(messages):
                title += "\n" + tr("仅向当前服务商发送同源历史，其他记录仅在本地显示。")
        except AIError as exc:
            title += "\n" + tr(str(exc))
        self.provider_info.setText(title)
        rows = [(m["role"], m["content"]) for m in messages]
        # Keep unsaved turns at their original position, outside the API context.
        for position, question, answer in reversed(self.temporary):
            rows[position:position] = [("user", question), ("assistant", answer + tr("（未保存）"))]
        if self.session.pending:
            rows.append(("user", self.session.pending[1]))
        self.saved_count = len(messages)
        self.view.clear()
        cursor = self.view.textCursor()
        cursor.beginEditBlock()
        for index, (role, text) in enumerate(rows):
            own = role == "user"
            block = QTextBlockFormat()
            block.setAlignment(Qt.AlignmentFlag.AlignRight if own else Qt.AlignmentFlag.AlignLeft)
            block.setLeftMargin(30 if own else 4)
            block.setRightMargin(4 if own else 30)
            block.setBottomMargin(10)
            if index:
                cursor.insertBlock(block)
            else:
                cursor.setBlockFormat(block)
            style = QTextCharFormat()
            style.setForeground(QColor("#075d59" if own else "#293752"))
            style.setBackground(QColor("#d8f5ed" if own else "#e6ecfa"))
            cursor.insertText(text, style)
        cursor.endEditBlock()
        self.view.setTextCursor(cursor)
        self.view.ensureCursorVisible()
        self.update_controls()

    def update_controls(self):
        busy = self.session.pending is not None
        text = self.input.toPlainText()
        self.input.setReadOnly(busy)
        self.button.setText(tr("取消" if busy else "发送"))
        self.button.setEnabled(busy or (bool(text.strip()) and len(text) <= 1000))
        self.count.setText(f"{len(text)}/1000")
        feedback = self.session.error_text(*self.feedback) if isinstance(self.feedback, tuple) else tr(self.feedback)
        self.status.setText(self.session.notice("thinking") if busy else
                            tr("消息过长，请分开发送。") if len(text) > 1000 else feedback)

    def action(self):
        if self.session.pending:
            self.session.cancel()
        else:
            self.send()

    def send(self):
        text = self.input.toPlainText()
        if self.session.pending or not text.strip() or self.input.composing:
            return
        try:
            self.session.send(text)
        except AIError as error:
            self.feedback = (error.code, str(error))
        except HistoryError as error:
            self.feedback = str(error)
        else:
            self.feedback = ""
            self.render()
        self.update_controls()

    def cancelled(self):
        self.feedback = "已取消。服务商可能仍会处理已收到的请求并计费。"
        self.render()
        if self.isVisible():
            self.input.setFocus()

    def completed(self, result, warning):
        if result.code == "ok":
            if warning:
                self.temporary.append((self.saved_count, self.input.toPlainText(), result.content))
            self.input.clear()
            self.input.document().clearUndoRedoStacks()
            self.feedback = warning
        else:
            self.feedback = (result.code, result.message)
        self.render()
        if self.isVisible():
            self.input.setFocus()

    def settings_changed(self, endpoint_changed, background):
        if endpoint_changed or (not background and not self.isVisible()):
            self.session.cancel()
        if self.isVisible():
            self.render()

    def confirm_clear(self):
        role = self.session.role
        box = QMessageBox(self)
        box.setWindowTitle(tr("清空记忆"))
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(tr("确定清空与{name}的全部本地聊天记录吗？包括所有服装、损坏备份和当前请求。此操作无法撤销，不影响其他角色。", name=self.name.text()))
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.button(QMessageBox.StandardButton.Yes).setText(tr("是"))
        box.button(QMessageBox.StandardButton.No).setText(tr("否"))
        box.setDefaultButton(QMessageBox.StandardButton.No)
        if box.exec() == QMessageBox.StandardButton.Yes and role == self.session.role:
            try:
                self.session.clear()
            except HistoryError as error:
                self.feedback = str(error)
                self.render()
            else:
                self.reset_role()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and not self.input.composing:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if not load_config().ai_background_reply_enabled:
            self.session.cancel()
        super().closeEvent(event)
