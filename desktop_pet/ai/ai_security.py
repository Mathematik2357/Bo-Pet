"""Endpoint policy and user-bound credential storage. No network access."""
import base64
import os
import re
import sys
from urllib.parse import urlsplit

from desktop_pet.ai.ai_providers import DEFAULT_MODEL, DEFAULT_URL
OFFICIAL = "https://api.deepseek.com:443"


class AIError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def origin(url, *, mock=False):
    try:
        if not url.isascii() or not url.isprintable() or any(c in url for c in " \\#?"):
            raise ValueError
        parts = urlsplit(url)
        host = parts.hostname
        if not host or parts.username is not None or parts.netloc.endswith(":"):
            raise ValueError
        if not re.fullmatch(r"[a-z0-9.-]+", host) or any(
            not label or label.startswith("-") or label.endswith("-") for label in host.split(".")
        ):
            raise ValueError
        local = mock and parts.scheme == "http" and host == "127.0.0.1"
        if parts.scheme != "https" and not local:
            raise ValueError
        port = parts.port if parts.port is not None else (80 if local else 443)
        if not port or parts.netloc.lower() not in (host, f"{host}:{port}"):
            raise ValueError
        return f"{parts.scheme}://{host}:{port}"
    except (AttributeError, ValueError):
        raise AIError("url", "请输入完整 HTTPS 地址，不含登录信息、查询参数或片段。") from None


def validate(url, model, *, mock=False):
    source = origin(url, mock=mock)
    if not re.fullmatch(r"[A-Za-z0-9_.:/@+-]{1,200}", model):
        raise AIError("model", "请检查模型名称，不能留空或包含空格。")
    return source


def check_key(key):
    if not key:
        raise AIError("missing", "请为当前接口配置 API Key。")
    if not key.isascii() or not key.isprintable() or " " in key:
        raise AIError("key", "密钥格式无效，请检查空格或换行。")
    return key


def _dpapi(data, source, decrypt):
    if sys.platform != "win32":
        raise OSError
    import ctypes as ct
    from ctypes import wintypes as wt

    class Blob(ct.Structure):
        _fields_ = [("size", wt.DWORD), ("data", ct.c_void_p)]

    crypt = ct.WinDLL("crypt32")
    func = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    ptr = ct.POINTER(Blob)
    func.argtypes = [ptr, ct.c_void_p, ptr, ct.c_void_p, ct.c_void_p, wt.DWORD, ptr]
    func.restype = wt.BOOL
    free = ct.WinDLL("kernel32").LocalFree
    free.argtypes = [ct.c_void_p]
    free.restype = ct.c_void_p
    def blob(raw):
        return Blob(len(raw), ct.cast(ct.create_string_buffer(raw), ct.c_void_p))

    output = Blob()
    # Bind the origin inside DPAPI as well as in the configuration metadata.
    if not func(blob(data), None, blob(source.encode()), None, None, 1, output):
        raise OSError
    try:
        return ct.string_at(output.data, output.size)
    finally:
        ct.memset(output.data, 0, output.size)
        free(output.data)


def encrypt(key, source):
    check_key(key)
    try:
        return base64.b64encode(_dpapi(key.encode(), source, False)).decode()
    except (OSError, ValueError, AttributeError):
        raise AIError("encrypt", "无法安全加密密钥，未保存。") from None


_session = None


def _vault(operation, source, token, key=None):
    from desktop_pet.platforms.macos.macos_keychain import item
    if not re.fullmatch(r"keychain:v1:[0-9a-f]{32}", token):
        raise AIError("decrypt", "无法识别本机凭据，请重新填写或清除。")
    try:
        return item(operation, source + "|" + token, key)
    except (OSError, ValueError, AttributeError, TypeError):
        raise AIError("keychain", "无法访问钥匙串。请检查授权，或重新输入并勾选仅本次使用。") from None


def binding(provider, source):
    return provider + "|" + source


def _record(settings, source):
    scope = binding(settings.provider_id, source)
    token = settings.credentials.get(scope, "")
    if not isinstance(token, str):
        raise AIError("decrypt", "无法识别本机凭据，请重新填写或清除。")
    # v1 used origin-only entropy. Only the original provider may read it.
    if token.startswith("legacy:"):
        owner = "deepseek" if source == OFFICIAL else "custom"
        if settings.provider_id != owner:
            raise AIError("decrypt", "无法识别本机凭据，请重新填写或清除。")
        return source, token[7:]
    return scope, token


def describe(settings, source, typed):
    """Identify a source without fetching or decrypting its secret for display."""
    if typed:
        check_key(typed)
        return "typed"
    if sys.platform == "darwin" and binding(settings.provider_id, source) in (_session or {}):
        return "session"
    if _record(settings, source)[1]:
        return "vault" if sys.platform == "darwin" else "saved"
    if settings.provider_id == "deepseek" and source == OFFICIAL and os.environ.get("DEEPSEEK_API_KEY"):
        return "env"
    return "missing"


def save_credentials(settings, writer, changes, source="", typed="", *, session=False, clear=False):
    global _session
    mac = sys.platform == "darwin"
    source = source or origin(settings.api_url)
    if source != origin(settings.api_url):
        raise AIError("url", "接口地址无效。")
    pid = settings.provider_id
    scope = binding(pid, source)
    old_scope, old = _record(settings, source)
    keys = dict(settings.credentials)
    changes = dict(changes)
    token = ""
    if clear:
        keys.pop(scope, None)
    elif typed:
        check_key(typed)
        if mac and not session:
            from uuid import uuid4
            token = "keychain:v1:" + uuid4().hex
            _vault("add", scope, token, typed)
        elif not mac:
            token = encrypt(typed, scope)
        if token:
            keys[scope] = token
    if not clear:
        profiles = dict(settings.profiles)
        profiles[pid] = dict(api_url=settings.api_url, model=settings.model, effort=settings.effort)
        changes.update(provider_id=pid, profiles=profiles, **profiles[pid])
    changes.update(credentials=keys)
    try:
        writer(**changes)
    except (OSError, ValueError):
        if mac and token:
            _vault("delete", scope, token)
        raise
    if mac:
        if clear or typed:
            _session = dict(_session or {})
            _session.pop(scope, None)
            if typed and session and not clear:
                _session[scope] = typed
        if old.startswith("keychain:v1:") and (clear or token):
            try:
                _vault("delete", old_scope, old)
            except AIError:
                return "配置已更新，但旧钥匙串条目未能删除，请在钥匙串访问中检查 DesktopPet。"
    return ""


def credential(settings, source, typed=""):
    if typed:
        return check_key(typed), "本次输入"
    scope = binding(settings.provider_id, source)
    if sys.platform == "darwin" and scope in (_session or {}):
        return _session[scope], "仅本次使用"
    account, token = _record(settings, source)
    if token:
        if sys.platform == "darwin":
            return check_key(_vault("read", account, token)), "本机已保存"
        try:
            raw = base64.b64decode(token, validate=True)
            return check_key(_dpapi(raw, account, True).decode()), "本机已保存"
        except (OSError, ValueError, AttributeError):
            raise AIError("decrypt", "本机密钥无法解密，请重新填写或清除。") from None
    if settings.provider_id == "deepseek" and source == OFFICIAL:
        key = os.environ.get("DEEPSEEK_API_KEY", "")
        if key:
            return check_key(key), "环境变量"
    raise AIError("missing", "请为当前接口配置 API Key。")
