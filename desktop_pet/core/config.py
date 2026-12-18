import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile

from desktop_pet.ai.ai_providers import DEFAULT_MODEL, DEFAULT_URL, PROVIDERS, levels
from desktop_pet.ai.ai_security import AIError, OFFICIAL, binding, origin
from desktop_pet.core.resource_paths import DEFAULT_CHARACTER, DEFAULT_SKIN, is_asset_key, user_data_dir


CONFIG_PATH = user_data_dir() / "config.json"
HISTORY_DIR = user_data_dir() / "history"
LOG_PATH = user_data_dir() / "DesktopPet.log"
GREETING_PATH = user_data_dir() / "hourly_greetings.sqlite3"
LEGACY_CONFIG_PATH = (
    Path.home() / "MyCode" / "DesktopPet" / "config.json"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[2] / "config.json"
)
SCALE_RANGE = (25, 200)
OPACITY_RANGE = (10, 100)
SOUND_VOLUME_RANGE = (0, 200)
POMODORO_RANGE = (10, 60)
DEFAULT_POMODORO_MINUTES = 25

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PetConfig:
    language: str = "zh_CN"
    ai_response_language: str = "follow_ui"
    x: int | None = None
    y: int | None = None
    scale_percent: int = 100
    opacity_percent: int = 100
    affection: int = 0
    current_character: str = DEFAULT_CHARACTER
    current_skin: str = DEFAULT_SKIN
    auto_sleep_enabled: bool = True
    auto_walk_enabled: bool = True
    walk_at_current_height: bool = False
    gravity_enabled: bool = True
    hourly_greeting_enabled: bool = True
    sound_enabled: bool = True
    sound_volume: int = 100
    skin_by_character: dict[str, str] = field(default_factory=dict)
    pomodoro_minutes: int = DEFAULT_POMODORO_MINUTES
    provider_id: str = "deepseek"
    effort: str = "off"
    profiles: dict = field(default_factory=dict)
    credentials: dict = field(default_factory=dict, repr=False)
    api_url: str = DEFAULT_URL
    model: str = DEFAULT_MODEL
    api_key_encrypted: str = field(default="", repr=False)
    api_key_origin: str = ""
    ai_background_reply_enabled: bool = True


_AI_DEFAULTS = {
    "api_url": DEFAULT_URL,
    "model": DEFAULT_MODEL,
    "api_key_encrypted": "",
    "api_key_origin": "",
    "ai_background_reply_enabled": True,
}
_DOCUMENT_DEFAULTS = {
    **_AI_DEFAULTS,
    "language": "zh_CN", "ai_response_language": "follow_ui",
    "current_skin": DEFAULT_SKIN,
    "current_character": DEFAULT_CHARACTER,
    "auto_sleep_enabled": True,
    "auto_walk_enabled": True,
    "walk_at_current_height": False,
    "gravity_enabled": True,
    "hourly_greeting_enabled": True,
    "sound_enabled": True,
    "sound_volume": 100,
    "pomodoro_minutes": DEFAULT_POMODORO_MINUTES,
}


def _coordinate(value):
    if type(value) is int and -(2**31) <= value < 2**31:
        return value
    return None


def _percentage(value, limits):
    if type(value) is not int:
        return 100
    return max(limits[0], min(value, limits[1]))


def _enabled(data, key):
    value = data.get(key)
    return value if type(value) is bool else _DOCUMENT_DEFAULTS[key]


def _read_document(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("配置应为 JSON 对象")
    return data


def _character_and_skin(data):
    character = data.get("current_character", DEFAULT_CHARACTER)
    if not is_asset_key(character):
        # An invalid role cannot supply a skin name for the fallback character.
        logger.warning("角色名无效：%r，使用默认角色和服装", character)
        return DEFAULT_CHARACTER, DEFAULT_SKIN
    skin = data.get("current_skin", DEFAULT_SKIN)
    if not is_asset_key(skin):
        logger.warning("服装名无效：%r，使用当前角色的默认服装", skin)
        skin = DEFAULT_SKIN
    return character, skin


def _source(url):
    try:
        return origin(url)
    except AIError:
        return ""


def _migrate_ai(data):
    """Move legacy ciphertext intact. Never require decryption or Keychain at startup."""
    url = data.get("api_url", DEFAULT_URL)
    src = _source(url)
    pid = data.get("provider_id")
    if not isinstance(pid, str) or pid not in PROVIDERS:
        pid = "deepseek" if src == OFFICIAL else "custom"
        data["provider_id"] = pid
    model = data.get("model", DEFAULT_MODEL)
    default = "off" if pid == "deepseek" and model == DEFAULT_MODEL else "auto"
    data.setdefault("effort", default)
    profiles = data.setdefault("profiles", {})
    if isinstance(profiles, dict):
        profiles.setdefault(pid, dict(api_url=url, model=model, effort=data["effort"]))
    keys = data.setdefault("credentials", {})
    old, bound = data.get("api_key_encrypted"), data.get("api_key_origin")
    if isinstance(keys, dict) and old and isinstance(old, str) and bound and _source(bound) == bound:
        owner = "deepseek" if bound == OFFICIAL else "custom"
        key = binding(owner, bound)
        if key not in keys:
            keys[key] = "legacy:" + old
            data.update(api_key_encrypted="", api_key_origin="")


def _settings_from_document(data):
    data = dict(data)
    _migrate_ai(data)
    pid = data["provider_id"]
    effort = data["effort"]
    if effort not in levels(pid, data.get("api_url", DEFAULT_URL), data.get("model", DEFAULT_MODEL)):
        effort = "auto"
    keys = data["credentials"] if isinstance(data["credentials"], dict) else {}
    source = _source(data.get("api_url", DEFAULT_URL))
    token = keys.get(binding(pid, source))
    data.update(api_key_encrypted=token.removeprefix("legacy:") if isinstance(token, str) else "",
                api_key_origin=source if token else "")
    character, skin = _character_and_skin(data)
    remembered = data.get("skin_by_character")
    if not isinstance(remembered, dict):
        remembered = {}
    skins = {key: value for key, value in remembered.items()
             if is_asset_key(key) and is_asset_key(value)}
    skins[character] = skin
    affection = data.get("affection", 0)
    if type(affection) is not int or affection < 0:
        affection = 0
    pomodoro_minutes = data.get("pomodoro_minutes")
    if type(pomodoro_minutes) is not int or not POMODORO_RANGE[0] <= pomodoro_minutes <= POMODORO_RANGE[1]:
        pomodoro_minutes = DEFAULT_POMODORO_MINUTES
    return PetConfig(
        **{k: data[k] if type(data.get(k)) is type(v) else v for k, v in _AI_DEFAULTS.items()},
        provider_id=pid, effort=effort, credentials=keys,
        profiles=data["profiles"] if isinstance(data["profiles"], dict) else {},
        language="en_US" if data.get("language") == "en_US" else "zh_CN",
        ai_response_language=data.get("ai_response_language") if data.get("ai_response_language") in
            ("zh_CN", "en_US", "auto") else "follow_ui",
        x=_coordinate(data.get("x")),
        y=_coordinate(data.get("y")),
        scale_percent=_percentage(data.get("scale_percent"), SCALE_RANGE),
        opacity_percent=_percentage(data.get("opacity_percent"), OPACITY_RANGE),
        affection=affection,
        current_character=character,
        current_skin=skin,
        skin_by_character=skins,
        auto_sleep_enabled=_enabled(data, "auto_sleep_enabled"),
        auto_walk_enabled=_enabled(data, "auto_walk_enabled"),
        walk_at_current_height=_enabled(data, "walk_at_current_height"),
        gravity_enabled=_enabled(data, "gravity_enabled"),
        hourly_greeting_enabled=_enabled(data, "hourly_greeting_enabled"),
        sound_enabled=_enabled(data, "sound_enabled"),
        sound_volume=_percentage(data.get("sound_volume"), SOUND_VOLUME_RANGE),
        pomodoro_minutes=pomodoro_minutes,
    )


def _load_document():
    try:
        data = _read_document(CONFIG_PATH)
    except FileNotFoundError:
        return _initialize_config()

    migrate = "profiles" not in data or "credentials" not in data or "provider_id" not in data
    _migrate_ai(data)
    missing = {key: default for key, default in _DOCUMENT_DEFAULTS.items() if key not in data}
    if "skin_by_character" not in data:
        character, skin = _character_and_skin(data)
        missing["skin_by_character"] = {character: skin}
    if missing or migrate:
        data.update(missing)
        try:
            _write_config(data, replace_existing=True)
        except OSError as error:
            logger.warning("无法补全配置 %s：%s", CONFIG_PATH, error)
    return data


def _initialize_config():
    data = {}
    try:
        if sys.platform == "win32" and not os.environ.get("DESKTOPPET_DATA_DIR"):
            legacy = _read_document(LEGACY_CONFIG_PATH)
            allowed = {"x", "y", "scale_percent", "opacity_percent", "affection",
                       "current_character", "current_skin", "skin_by_character",
                       "auto_sleep_enabled", "auto_walk_enabled", "walk_at_current_height", "gravity_enabled",
                       "hourly_greeting_enabled", "sound_enabled", "sound_volume", "pomodoro_minutes"}
            data = {k: legacy[k] for k in allowed if k in legacy}
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as error:
        logger.warning("无法读取旧配置 %s：%s", LEGACY_CONFIG_PATH, error)

    data = asdict(_settings_from_document(data))
    try:
        _write_config(data, replace_existing=False)
    except FileExistsError:
        # Another instance initialized AppData after our first read.
        return _load_document()
    except OSError as error:
        logger.warning("无法创建配置 %s：%s", CONFIG_PATH, error)
    return data


def load_config():
    try:
        return _settings_from_document(_load_document())
    except (OSError, ValueError) as error:
        logger.warning("无法读取配置 %s：%s", CONFIG_PATH, error)
        return PetConfig()


def save_config(**changes):
    # Save only fields owned by the caller; preserve skin selection and unknown settings.
    data = _load_document()
    if "credentials" in changes and (not isinstance(data.get("credentials"), dict)
                                      or not isinstance(data.get("profiles"), dict)):
        raise ValueError("Invalid profile storage")
    data.update(changes)
    _write_config(data, replace_existing=True)


def _write_config(data, *, replace_existing):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=CONFIG_PATH.parent,
            prefix=".config-",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            json.dump(data, stream, indent=2)
            stream.write("\n")
        if replace_existing:
            temporary_path.replace(CONFIG_PATH)
        elif os.name == "posix":
            # POSIX rename would replace another instance's new config.
            os.link(temporary_path, CONFIG_PATH)
        else:
            # On Windows rename fails atomically if the destination already exists.
            temporary_path.rename(CONFIG_PATH)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
