"""Role-scoped request lifetime independent of chat window visibility."""
from dataclasses import replace
from desktop_pet.core.i18n import language, tr, request_prompt
from PyQt6.QtCore import QObject, pyqtSignal

from hashlib import sha256
from desktop_pet.ai.ai_security import AIError, origin
from desktop_pet.ai.chat_history import History, HistoryError
from desktop_pet.core.config import load_config
from desktop_pet.core.dialogues import load_role_dialogues

STATUS = {
    "missing": "ai_missing_key", "key": "ai_auth_error", "decrypt": "ai_auth_error",
    "auth": "ai_auth_error", "timeout": "ai_timeout", "rate": "ai_rate_limit",
    "balance": "ai_insufficient_balance", "network": "ai_network_error",
    "certificate": "ai_network_error", "tls": "ai_network_error", "backend": "ai_network_error",
    "thinking": "ai_thinking",
}


def build_messages(prompt, history, text):
    if not isinstance(text, str) or not text.strip():
        raise AIError("input", "请先输入消息。")
    if len(text) > 1000:
        raise AIError("input", "每次最多输入 1000 个字符，请分开发送。")
    pairs = []
    budget = 8000
    for end in range(len(history), 1, -2):
        user, answer = history[end-2:end]
        if user["role"] != "user" or answer["role"] != "assistant":
            continue
        budget -= len(user["content"]) + len(answer["content"])
        if budget < 0:
            break
        pairs.append((user, answer))
        if len(pairs) == 10:
            break
    result = [dict(role="system", content=prompt)]
    for pair in reversed(pairs):
        result.extend(dict(role=m["role"], content=m["content"]) for m in pair)
    result.append(dict(role="user", content=text))
    return result


def identity(settings):
    return settings.provider_id, sha256(origin(settings.api_url).encode()).hexdigest()


def same_source(messages, scope):
    return [item for i in range(0, len(messages)-1, 2)
            if all((m.get("provider_id"), m.get("source_id")) == scope for m in messages[i:i+2])
            for item in messages[i:i+2]]


class ChatSession(QObject):
    # Result, persistence status (empty on success).
    completed = pyqtSignal(object, str)
    cancelled = pyqtSignal()

    def __init__(self, pet, client, history=None):
        super().__init__(pet)
        self.pet = pet
        self.client = client
        self.history = history or History()
        self.pending = None
        self.version = 0
        self.role = pet.current_character
        self.lines = pet._dialogues
        language.changed.connect(self.language_changed)
        pet.character_changed.connect(self._switch)
        # A skin change deliberately does not invalidate the current role.
        client.finished.connect(self._finish)
        client.stopping.connect(self._invalidate)

    def language_changed(self):
        self.lines = self.pet._dialogues
        if self.pending and load_config().ai_response_language == "follow_ui":
            self.cancel()

    def cancel(self):
        busy = self.pending is not None
        self._invalidate()
        if busy:
            self.cancelled.emit()

    def error_text(self, code, detail):
        if code == "missing":
            return self.notice(code) + tr(" 请前往设置 → AI 对话设置。")
        return self.notice(code) + " " + tr(detail)

    def _invalidate(self):
        self.pet.clear_ai_bubbles()
        self.version += 1
        previous, self.pending = self.pending, None
        if previous:
            self.client.cancel(previous[0])

    def _switch(self):
        self._invalidate()
        self.role = self.pet.current_character
        self.lines = self.pet._dialogues

    def clear(self):
        self._invalidate()
        self.history.clear(self.role)

    def messages(self):
        return self.history.snapshot(self.role)[0]

    def notice(self, code):
        return self.lines.line(STATUS.get(code, "ai_error"))

    def send(self, text):
        if self.pending:
            raise AIError("busy", "请等待当前回复。")
        self.lines = load_role_dialogues(self.pet.character_directories)
        history, epoch = self.history.snapshot(self.role)
        settings = load_config()
        scope = identity(settings)
        history = same_source(history, scope)
        messages = build_messages(request_prompt(self.lines.system_prompt, settings.ai_response_language), history, text)
        rid = self.client.send(settings, messages, role_id=self.role,
                               version=self.version)
        self.pending = (rid, text, epoch, scope)
        return rid

    def _finish(self, result):
        if (not self.pending or result.request_id != self.pending[0]
                or result.role_id != self.role or result.version != self.version):
            return
        _, text, epoch, scope = self.pending
        self.pending = None
        warning = ""
        if result.code == "ok":
            if not isinstance(result.content, str) or not result.content.strip():
                result = replace(result, code="response", content="", message="回复为空。")
            else:
                try:
                    self.history.append(self.role, text, result.content, epoch, scope)
                except HistoryError as error:
                    warning = tr("本次回复未保存。") + tr(str(error))
                self.pet.show_ai_reply(result.content)
        self.completed.emit(result, warning)
