import json
from desktop_pet.core.i18n import language, tr
import logging
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from random import choice

from desktop_pet.core.resource_paths import is_regular_asset


logger = logging.getLogger(__name__)

DEFAULT_PROMPT = "你是一位友善的桌面伙伴。用简短自然的中文接着最近的话题聊，不编造记忆或未执行的操作。"

_SYSTEM_DEFAULTS = {
    "ai_missing_key": "请在设置中配置 API Key。",
    "ai_thinking": "正在想怎么回复你。",
    "ai_timeout": "等待超时，请稍后重试。",
    "ai_auth_error": "请检查密钥和访问权限。",
    "ai_rate_limit": "请求较多，请稍后再试。",
    "ai_insufficient_balance": "账户余额不足。",
    "ai_network_error": "连接失败，请检查网络。",
    "ai_error": "暂时无法回复，请稍后重试。",
    "pomodoro_start": "已开始 {minutes} 分钟的专注计时。",
    "pomodoro_end": "专注结束，休息一下吧。",
    "cpu_high": "当前 CPU 使用率较高。",
}


@dataclass(frozen=True)
class RoleDialogues:
    click_lines: tuple[str, ...]
    scheduled_greetings: dict[str, tuple[str, ...]]
    system_lines: dict[str, tuple[str, ...]]
    system_prompt: str = DEFAULT_PROMPT

    def line(self, key, *, minutes=None):
        options = self.system_lines.get(key)
        text = choice(options) if options else tr(_SYSTEM_DEFAULTS.get(key, ""))
        if "{minutes}" in text:
            if type(minutes) is not int:
                return tr("专注计时已开始。")
            return text.replace("{minutes}", str(minutes))
        return text


def _read_lines(value, *, allow_minutes=False):
    if not isinstance(value, list):
        return ()
    valid = []
    for text in value:
        if not isinstance(text, str) or not text.strip():
            continue
        # Only the literal named token is supported, never format expressions.
        remainder = text.replace("{minutes}", "") if allow_minutes else text
        if "{" not in remainder and "}" not in remainder:
            valid.append(text.strip())
    return tuple(valid)


def _read_document(path):
    try:
        if not is_regular_asset(path):
            return {}
        document = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(document, dict):
            raise ValueError("台词配置应为 JSON 对象")
        return document
    except (OSError, ValueError, RecursionError) as error:
        logger.warning("无法读取台词 %s：%s", path, error)
        return {}


def _read_greetings(document):
    greetings = document.get("scheduled_greetings")
    if not isinstance(greetings, dict):
        return {}
    result = {}
    for slot, values in greetings.items():
        lines = _read_lines(values)
        if lines and re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", slot):
            result[slot] = lines
    return result


def load_dialogues(path):
    """Read click lines and local-time greetings from one dialogue file."""
    document = _read_document(path)
    return _read_lines(document.get("click_lines")), _read_greetings(document)


def load_role_dialogues(character_directories):
    """Merge valid overrides per field and time slot, within a single role."""
    click_lines = (tr("你好！"),)
    greetings = {}
    system_lines = {}
    prompt = DEFAULT_PROMPT if language.code == "zh_CN" else "Be a kind, concise desktop companion. Never invent memories or actions."
    # Directories arrive in priority order. Apply the lower-priority layer first.
    for directory in reversed(tuple(character_directories)):
        document = _read_document(directory / ("dialogues.en_US.json" if language.code == "en_US" else "dialogues.json"))
        click_lines = _read_lines(document.get("click_lines")) or click_lines
        greetings.update(_read_greetings(document))
        candidate = document.get("system_prompt")
        if isinstance(candidate, str) and candidate.strip():
            prompt = candidate.strip()
        for key in _SYSTEM_DEFAULTS:
            value = document.get(key)
            if isinstance(value, str):
                value = [value]
            lines = _read_lines(value, allow_minutes=key == "pomodoro_start")
            if lines:
                system_lines[key] = lines
    return RoleDialogues(click_lines, greetings, system_lines, prompt)


def claim_hourly_greeting(path, day, slot):
    """Commit the slot before display so another process cannot play it again."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=0.1)) as database, database:
        database.execute(
            "CREATE TABLE IF NOT EXISTS greetings ("
            "day TEXT NOT NULL, slot TEXT NOT NULL, PRIMARY KEY (day, slot))"
        )
        claim = database.execute(
            "INSERT OR IGNORE INTO greetings (day, slot) VALUES (?, ?)", (day, slot)
        )
        return claim.rowcount == 1
