"""Application-owned, non-streaming Chat Completions transport."""
import json
from dataclasses import dataclass, field, replace
from uuid import uuid4

from PyQt6.QtCore import QObject, QTimer, QUrl, Qt, pyqtSignal
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply, QSslSocket

from desktop_pet.ai.ai_security import AIError, credential, validate
from desktop_pet.ai.ai_providers import plan


@dataclass(frozen=True)
class Result:
    request_id: str
    role_id: str
    version: int
    code: str
    message: str
    content: str = field(default="", repr=False)


def parse_response(status, error, data):
    failures = {
        400: ("parameters", "请求参数有误。"),
        401: ("auth", "认证失败，请检查密钥及权限。"),
        402: ("balance", "账户余额不足。"),
        403: ("auth", "认证失败，请检查密钥及权限。"),
        404: ("endpoint", "接口或模型不存在。"),
        429: ("rate", "请求过于频繁，请稍后再试。"),
    }
    if status in failures:
        raise AIError(*failures[status])
    if 300 <= status < 400:
        raise AIError("redirect", "已阻止重定向，请填写最终接口地址。")
    if status >= 500:
        raise AIError("server", "服务暂不可用。")
    if error == QNetworkReply.NetworkError.SslHandshakeFailedError:
        raise AIError("tls", "安全连接失败，请检查证书。")
    if error != QNetworkReply.NetworkError.NoError or not 200 <= status < 300:
        raise AIError("network", "无法连接，请检查网络及接口地址。")
    try:
        body = json.loads(data)
    except (ValueError, RecursionError):
        raise AIError("json", "接口未返回有效 JSON。") from None
    try:
        choices = body["choices"]
        if not isinstance(choices, list) or not isinstance(choices[0], dict):
            raise ValueError
        choice = choices[0]
        finish = choice.get("finish_reason")
        message = choice.get("message")
        if finish in ("content_filter", "safety", "refusal") or (isinstance(message, dict) and message.get("refusal")):
            raise AIError("refusal", "服务商拒绝了此请求，请调整内容。")
        if not isinstance(message, dict) or message.get("role", "assistant") != "assistant":
            raise ValueError
        content = message.get("content")
        if content is not None and not isinstance(content, str):
            raise ValueError
        content = (content or "").strip()
        if not content and (message.get("reasoning_content") or message.get("reasoning") or
                            (finish == "length" and _has_reasoning(body))):
            raise AIError("reasoning", "推理未产生正文，可能已用完输出预算。请尝试降低思考强度。")
        if finish == "length":
            raise AIError("length", "已达到输出或上下文上限，请缩短问题。")
        if finish not in ("stop", None) or "content" not in message:
            raise ValueError
        if not content:
            raise AIError("empty", "回复为空。")
        if any(tag in content.lower() for tag in ("<think", "</think", "<reasoning", "</reasoning")):
            raise ValueError
        content.encode("utf-8")
        return content
    except (KeyError, IndexError, TypeError, ValueError):
        raise AIError("response", "回复内容为空或格式不正确。") from None


def _has_reasoning(body):
    usage = body.get("usage")
    details = usage.get("completion_tokens_details") if isinstance(usage, dict) else None
    return isinstance(details, dict) and bool(details.get("reasoning_tokens"))


class AIClient(QObject):
    finished = pyqtSignal(object)
    stopping = pyqtSignal()

    def __init__(self, app, *, mock=False):
        super().__init__(app)
        self.network = QNetworkAccessManager(self)
        self.mock = mock
        self.local_port = None
        self.pending = {}
        app.aboutToQuit.connect(self.shutdown)

    def active(self, request_id):
        return request_id in self.pending

    def send(self, settings, messages, *, role_id="", version=0, operation="chat",
             typed=""):
        slot = (operation, role_id, version)
        if any(item[0] == slot for item in self.pending.values()):
            raise AIError("busy", "请求处理中，请稍候。")
        options, timeout = plan(settings, operation == "probe")
        if self.mock:
            # Isolated self-check never transmits a configured or environment key.
            if not self.local_port:
                raise AIError("missing", "未配置测试连接。")
            settings = replace(settings, api_url=f"http://127.0.0.1:{int(self.local_port)}/")
            typed = uuid4().hex
        source = validate(settings.api_url, settings.model, mock=self.mock)
        url = QUrl(settings.api_url, QUrl.ParsingMode.StrictMode)
        if not url.isValid() or origin_of_qurl(url) != source:
            raise AIError("url", "接口地址无效。")
        if self.mock and (url.scheme() != "http" or url.host() != "127.0.0.1"):
            raise AIError("mock", "测试仅允许回环服务及模拟凭据。")
        key, _ = credential(settings, source, typed)
        if url.scheme() == "https" and not QSslSocket.supportsSsl():
            raise AIError("backend", "当前环境缺少 TLS 支持。")
        body = dict(model=settings.model, messages=messages, stream=False, **options)
        request = QNetworkRequest(url)
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setRawHeader(b"Content-Type", b"application/json")
        request.setRawHeader(b"Authorization", b"Bearer " + key.encode())
        rid = uuid4().hex
        reply = self.network.post(request, json.dumps(body).encode())
        timer = QTimer(reply)
        timer.setSingleShot(True)
        timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.pending[rid] = (slot, reply, timer)
        timer.timeout.connect(lambda: self._finish(rid, "timeout", "请求超时，请稍后再试。"))
        reply.sslErrors.connect(lambda _: self._finish(rid, "certificate", "证书验证失败，已停止连接。"))
        reply.finished.connect(lambda: self._finish(rid))
        timer.start(min(timeout, 1500) if self.mock else timeout)
        return rid

    def cancel(self, rid):
        self._finish(rid, "cancelled", "已取消请求。")

    def shutdown(self):
        self.stopping.emit()
        for rid in list(self.pending):
            self.cancel(rid)

    def _finish(self, rid, code="ok", message="连接成功。"):
        item = self.pending.pop(rid, None)
        if not item:
            return
        (operation, role, version), reply, timer = item
        timer.stop()
        content = ""
        try:
            if code != "ok":
                reply.abort()
            else:
                status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
                content = parse_response(int(status or 0), reply.error(), bytes(reply.readAll()))
        except AIError as exc:
            code, message = exc.code, str(exc)
        finally:
            reply.deleteLater()
        if operation == "probe":
            if code == "ok":
                message = "聊天请求验证成功。"
            elif code in ("length", "reasoning", "refusal", "empty"):
                message = "接口已响应，未验证完整聊天回复。"
            content = ""
        self.finished.emit(Result(rid, role, version, code, message, content))


def origin_of_qurl(url):
    port = url.port(443 if url.scheme() == "https" else 80)
    return f"{url.scheme()}://{url.host()}:{port}"
