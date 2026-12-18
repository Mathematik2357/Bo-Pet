"""Verified Chat Completions presets. No network on import or selection."""
from dataclasses import dataclass, replace

DEFAULT_URL = "https://api.deepseek.com/chat/completions"
DEFAULT_MODEL = "deepseek-flash"


@dataclass(frozen=True)
class Provider:
    title: str
    url: str
    models: tuple
    levels: tuple
    auto: tuple
    field: str = "max_tokens"


KIMI = Provider("Kimi（月之暗面·国际）", "https://api.moonshot.ai/v1/chat/completions",
                ("kimi-k3.1-pro",), ("low", "high", "max"), (12288, 180), "max_completion_tokens")
PROVIDERS = {
    "deepseek": Provider("DeepSeek", DEFAULT_URL, (DEFAULT_MODEL, "deepseek-v4-pro"),
                         ("off", "low", "high", "max"), (6144, 120)),
    "openai": Provider("OpenAI", "https://api.openai.com/v1/chat/completions",
                       ("gpt-5-mini",), ("low", "medium", "high"), (4096, 90), "max_completion_tokens"),
    "gemini": Provider("Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                       ("gemini-3.1-flash-lite",), ("low", "medium", "high"), (4096, 90)),
    "kimi": KIMI,
    "kimi_cn": replace(KIMI, title="Kimi（月之暗面·中国）", url="https://api.moonshot.cn/v1/chat/completions"),
    "custom": Provider("自定义兼容接口", "", (), (), (2048, 90)),
}
BUDGET = {"off": (512, 30), "low": (2048, 60), "medium": (4096, 90),
          "high": (6144, 120), "max": (12288, 180)}


def levels(provider, url, model):
    spec = PROVIDERS[provider]
    if url == spec.url and model in spec.models:
        return (*spec.levels, "auto")
    return ("auto",)


def plan(settings, probe=False):
    pid = settings.provider_id
    spec = PROVIDERS[pid]
    allowed = levels(pid, settings.api_url, settings.model)
    effort = settings.effort if settings.effort in allowed else "auto"
    known = len(allowed) > 1
    if probe and known:
        effort = allowed[0]
    limit, seconds = BUDGET.get(effort, spec.auto if known else (2048, 90))
    if probe:
        limit, seconds = (128, 30) if effort == "off" else (512, 60)
    field = spec.field if settings.api_url == spec.url else "max_tokens"
    options = {field: limit}
    if effort != "auto":
        if pid == "deepseek":
            options["thinking"] = {"type": "disabled" if effort == "off" else "enabled"}
        if effort != "off":
            options["reasoning_effort"] = effort
    return options, seconds * 1000


def select(settings, pid):
    spec = PROVIDERS[pid]
    if settings.provider_id == pid:
        return settings
    data = settings.profiles.get(pid)
    data = data if isinstance(data, dict) else {}
    def value(key, fallback):
        v = data.get(key)
        return v if isinstance(v, str) else fallback
    url = value("api_url", spec.url)
    model = value("model", next(iter(spec.models), ""))
    effort = value("effort", "off" if pid == "deepseek" else "auto")
    return replace(settings, provider_id=pid, api_url=url, model=model,
                   effort=effort if effort in levels(pid, url, model) else "auto",
                   api_key_encrypted="", api_key_origin="")
