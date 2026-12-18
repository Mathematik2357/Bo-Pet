"""DLC 10B. No remote traffic, no access to the default user profile."""
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class Handler(BaseHTTPRequestHandler):
    requests = []
    answer = "Reply " * 120

    def log_message(self, *args):
        pass

    def do_POST(self):
        self.requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        payload = json.dumps({"choices": [{"message": {
            "content": self.answer, "reasoning_content": "not for history"}, "finish_reason": "stop"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except OSError:
            pass


def check(directory, port):
    os.environ["DESKTOPPET_DATA_DIR"] = directory
    os.environ.pop("DEEPSEEK_API_KEY", None)
    sys.path.insert(0, str(ROOT))
    from desktop_pet.core import config
    from desktop_pet.ai import ai_security as auth
    from desktop_pet.ai.ai_providers import PROVIDERS, plan, select
    from desktop_pet.ai.ai_client import AIClient, parse_response
    from desktop_pet.app import QApplication, DesktopPet, ChatWindow, ChatSession, SettingsDialog
    from desktop_pet.ai.chat_session import same_source, identity
    from PyQt6.QtNetwork import QNetworkReply, QNetworkProxy
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QMessageBox
    from desktop_pet.core.i18n import language

    app = QApplication([])
    if sys.platform == "win32":
        blob = auth.encrypt("legacy-test", auth.OFFICIAL)
        config.CONFIG_PATH.write_text(json.dumps(dict(api_url=auth.DEFAULT_URL, model=auth.DEFAULT_MODEL,
             api_key_encrypted=blob, api_key_origin=auth.OFFICIAL, other=87)))
        for _ in range(2):
            cfg = config.load_config()
            assert auth.credential(cfg, auth.OFFICIAL)[0] == "legacy-test"
            assert json.loads(config.CONFIG_PATH.read_text())["other"] == 87
        config.save_config(sound_volume=91)
        assert auth.credential(config.load_config(), auth.OFFICIAL)[0] == "legacy-test"
    cfg = config.load_config()
    p = DesktopPet(cfg)
    p.show()
    net = AIClient(app, mock=True)
    net.local_port = port
    net.network.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
    p.chat = s = ChatSession(p, net)
    chat = ChatWindow(s)
    chat.open_chat()
    dialog = SettingsDialog(p, net)
    ui = dialog.ai
    ui.saved.connect(chat.settings_changed)
    results = []
    net.finished.connect(results.append)

    def done():
        for _ in range(300):
            QTest.qWait(10)
            if not net.pending:
                return
        raise AssertionError("loopback timeout")

    expected = {"off": (512,30000), "low": (2048,60000), "medium": (4096,90000),
                "high": (6144,120000), "max": (12288,180000)}
    for pid, spec in PROVIDERS.items():
        ui.provider.setCurrentIndex(ui.provider.findData(pid))
        assert (spec.field == "max_completion_tokens") == (pid in ("openai", "kimi", "kimi_cn"))
        assert ui.url.text() == spec.url
        if pid == "custom":
            ui.url.setText("https://example.org/chat")
        for model in (*spec.models, "example-unknown"):
            ui.models.setEditText(model)
            choices = (*spec.levels,"auto") if model in spec.models else ("auto",)
            assert tuple(ui.effort.itemData(i) for i in range(ui.effort.count())) == choices
            for i, effort in enumerate(choices):
                ui.effort.setCurrentIndex(i)
                draft = ui.draft()
                opts, ms = plan(draft)
                auto_budget = spec.auto if model in spec.models else (2048,90)
                assert (opts[spec.field],ms) == expected.get(effort, (auto_budget[0],auto_budget[1]*1000))
                assert len(set(opts) & {"max_tokens","max_completion_tokens"}) == 1
                if effort == "auto":
                    assert set(opts) == {spec.field}
                elif effort != "off":
                    assert opts["reasoning_effort"] == effort
                if pid=="deepseek" and effort!="auto":
                    assert opts["thinking"]["type"] == ("disabled" if effort=="off" else "enabled")
                else:
                    assert "thinking" not in opts
                net.send(draft, [])
                done()
                assert results[-1].code == "ok"
                assert Handler.requests[-1] == dict(model=model, stream=False, messages=[], **opts)
        ui.reset()
        if pid == "custom":
            ui.url.setText("https://example.org/chat")
            ui.models.setEditText("test")
        ui.key.setText("test-only")
        with patch("desktop_pet.ui.ai_settings.confirm", return_value=QMessageBox.StandardButton.Yes):
            ui.test_connection()
            done()
        assert results[-1].code == "ok" and results[-1].content == ""
        assert 8 < Handler.requests[-1][spec.field] <= 512
    print("PASS",len(Handler.requests),"preset, auto, unknown and probe requests")

    for code, choice in [
        ("length",dict(finish_reason="length", message=dict(content="partial"))),
        ("reasoning",dict(finish_reason="length", message=dict(content="",reasoning_content="secret"))),
        ("reasoning",dict(finish_reason="length", message=dict(content=None))),
        ("refusal",dict(finish_reason="content_filter")),
        ("empty",dict(message=dict(content=" "))),
        ("response",dict(message=dict(content=123))),
        ("response",dict(message=dict(content="<think>private</think>")))]:
        body = dict(choices=[choice], usage={"completion_tokens_details":{"reasoning_tokens":55}})
        try:
            parse_response(200, QNetworkReply.NetworkError.NoError, json.dumps(body).encode())
        except auth.AIError as e:
            assert e.code==code and "secret" not in str(e)
        else:
            raise AssertionError(code)

    if sys.platform == "win32":
        def switch(pid):
            ui.provider.setCurrentIndex(ui.provider.findData(pid))
        def active():
            saved = config.load_config()
            return auth.credential(saved, auth.origin(saved.api_url))[0]

        switch("deepseek")
        ui.key.setText("new-deep")
        ui.save()
        assert active()=="new-deep"
        s.history.append(s.role, "unknown", "legacy", "")
        chat.input.setPlainText("hello")
        chat.send()
        done()
        assert len(Handler.requests[-1]["messages"])==2
        assert s.messages()[-1]["content"]==Handler.answer.strip() and "not for history" not in chat.view.toPlainText()
        assert Handler.answer.strip() in chat.view.toPlainText() and len(p._bubble._text)<130
        assert "全文" in p._bubble._text
        assert "同源" in chat.provider_info.text()
        ui.models.setCurrentIndex(1)
        ui.save()
        assert active()=="new-deep"
        s.send("same")
        done()
        assert len(Handler.requests[-1]["messages"])==4
        for widget, idx in [(ui.models,0),(ui.effort,1),(ui.response,2)]:
            s.send("cancel")
            widget.setCurrentIndex(idx)
            ui.save()
            assert not s.pending and results[-1].code=="cancelled"
            QTest.qWait(50)
        assert len(s.messages())==6
        s.send("cancel on provider save")
        switch("openai")
        ui.key.setText("new-open")
        ui.save()
        assert active()=="new-open" and not s.pending and results[-1].code=="cancelled"
        QTest.qWait(60)
        s.send("fresh")
        done()
        assert len(Handler.requests[-1]["messages"])==2
        assert len(same_source(s.messages(),identity(config.load_config())))==2
        s.send("cancel on origin save")
        ui.url.setText("https://api.openai.com:444/v1/chat/completions")
        assert ui.source_id=="missing"
        ui.key.setText("other-port")
        ui.save()
        assert active()=="other-port" and not s.pending and results[-1].code=="cancelled"
        QTest.qWait(60)
        s.send("fresh")
        done()
        assert len(Handler.requests[-1]["messages"])==2
        ui.reset()
        ui.save()
        assert active()=="new-open"
        with patch("desktop_pet.ui.ai_settings.confirm",return_value=QMessageBox.StandardButton.Yes):
            ui.clear_saved()
        assert ui.source_id=="missing"
        switch("deepseek")
        ui.save()
        assert active()=="new-deep" and config.load_config().effort=="low"
        language.use("en_US")
        assert "local only" in chat.provider_info.text()
        for index, policy in enumerate(["English", "latest message", "Simplified Chinese", "English"]):
            ui.response.setCurrentIndex(index)
            ui.save()
            s.send("policy")
            done()
            messages = Handler.requests[-1]["messages"]
            assert messages[0]["role"] == "system" and policy in messages[0]["content"]
            assert sum(m["role"]=="system" for m in messages) == 1
            assert all(set(m)=={"role","content"} for m in messages)
        ui.response.setCurrentIndex(0)
        ui.save()
        s.send("cancel on follow-ui change")
        language.use("zh_CN")
        assert not s.pending and results[-1].code=="cancelled"
        for marker in ("new-open","new-deep","other-port","legacy-test"):
            assert marker not in config.CONFIG_PATH.read_text()
        with patch.dict(os.environ, DEEPSEEK_API_KEY="fake-env"):
            for pid, src in [("custom",auth.OFFICIAL),("deepseek","https://api.deepseek.com:444")]:
                try:
                    auth.credential(replace(cfg,provider_id=pid), src)
                except auth.AIError:
                    continue
                raise AssertionError("environment leaked")
        print("PASS DPAPI migration, clear, port binding, cancellation, local transcript, scoped context and bubbles")
    net.shutdown()
    chat.close()
    p.hide()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1",0), Handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            check(tmp,server.server_port)
        finally:
            server.shutdown()
