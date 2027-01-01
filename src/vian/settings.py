"""Read, check and combine settings. Later layers win, but a project file can only tighten."""
import json
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import paths

EXTRA = ("models", "prices", "tools")  # sections that are not simple settings
UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


class SettingsError(Exception):
    pass


def spec() -> dict:
    raw = tomllib.loads((paths.SPEC / "settings.toml").read_text())
    return {f"{s}.{k}": v for s, keys in raw.items() for k, v in keys.items()}


def seconds(text: str) -> float:
    m = re.fullmatch(r"([1-9]\d*)([smhd])", str(text))
    if not m:
        raise SettingsError(f"{text!r} is not a time. Use one such as 30s, 5m, 2h or 7d")
    return int(m[1]) * UNITS[m[2]]


def micros(dollars) -> int:
    return round(float(dollars) * 1_000_000)


def check(name: str, value, rule: dict):
    kind, is_number = rule["type"], isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "bool" and not isinstance(value, bool):
        raise SettingsError(f"{name} must be true or false")
    if kind == "choice" and value not in rule["choices"]:
        raise SettingsError(f"{name} must be one of: {', '.join(rule['choices'])}")
    if kind == "text" and not isinstance(value, str):
        raise SettingsError(f"{name} must be text")
    if kind == "int" and (not is_number or value != int(value)):
        raise SettingsError(f"{name} must be a whole number")
    if kind in ("int", "money", "share"):
        if not is_number or not rule["min"] <= value <= rule["max"]:
            raise SettingsError(f"{name} must be from {rule['min']} to {rule['max']}")
    if kind == "time" or (kind == "timenever" and value != "never"):
        try:
            seconds(value)
        except SettingsError as e:
            raise SettingsError(f"{name}: {e}") from None
    return value


def from_text(name: str, text: str, rule: dict):
    """Turn a command-line value such as '100' into the right type."""
    try:
        if rule["type"] == "bool":
            return {"true": True, "false": False}[text.lower()]
        if rule["type"] == "int":
            return int(text)
        if rule["type"] in ("money", "share"):
            return float(text)
    except (KeyError, ValueError):
        raise SettingsError(f"{name}: {text!r} is not a valid value") from None
    return text


def _looser(rule: dict, old, new) -> bool:
    if rule["type"] == "bool":
        return new and not old
    if rule["type"] == "choice":
        return rule["choices"].index(new) < rule["choices"].index(old)
    if rule["type"] == "time":
        return seconds(new) > seconds(old)
    return new > old


@dataclass
class Settings:
    values: dict = field(default_factory=dict)
    source: dict = field(default_factory=dict)
    extra: dict = field(default_factory=lambda: {k: {} for k in EXTRA})

    def __getitem__(self, name):
        return self.values[name]

    def missing(self) -> list[str]:
        return [n for n, r in spec().items() if r.get("required") and n not in self.values]


def _read(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text())
    except FileNotFoundError:
        return {}
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise SettingsError(f"{path}: {e}") from None


def load(folder: Path | None = None, options: dict | None = None) -> Settings:
    rules, out = spec(), Settings()
    for name, rule in rules.items():
        if "default" in rule:
            out.values[name], out.source[name] = rule["default"], "default"

    project = (folder or Path.cwd()) / ".vian" / "config.toml"
    layers = [(paths.user_config(), False)]
    if project.resolve() != paths.user_config().resolve():
        layers.append((project, True))
    for path, is_project in layers:
        for section, body in _read(path).items():
            if section in EXTRA:
                if is_project:
                    raise SettingsError(f"{path}: a project can't set [{section}]. Put it in {paths.user_config()}")
                out.extra[section] = body
                continue
            if not isinstance(body, dict) or not any(n.startswith(section + ".") for n in rules):
                raise SettingsError(f"{path}: unknown section or name {section!r}")
            for key, value in body.items():
                name = f"{section}.{key}"
                if name not in rules:
                    raise SettingsError(f"{path}: unknown setting {name}")
                try:
                    check(name, value, rules[name])
                except SettingsError as e:
                    raise SettingsError(f"{path}: {e}") from None
                if is_project:
                    if rules[name]["project"] == "no":
                        raise SettingsError(f"{path}: a project can't set {name}")
                    if name in out.values and _looser(rules[name], out.values[name], value):
                        raise SettingsError(f"{path}: a project can only make {name} stricter than {out.values[name]}")
                out.values[name], out.source[name] = value, str(path)
    for name, text in (options or {}).items():
        if name not in rules:
            raise SettingsError(f"unknown setting {name}")
        value = from_text(name, text, rules[name]) if isinstance(text, str) else text
        out.values[name], out.source[name] = check(name, value, rules[name]), "this command"

    v = out.values
    for low, high in (("repeats.note_at", "repeats.block_at"), ("repeats.block_at", "repeats.stop_at"),
                      ("history.shrink_to", "history.shrink_at"),
                      ("history.preview_chars", "history.big_result_chars")):
        if v[low] >= v[high]:
            raise SettingsError(f"{low} must be less than {high}")
    if v["step_limit.wrap_up_call"] and v["step_limit.wrap_up_usd"] >= v.get("limits.money_usd", float("inf")):
        raise SettingsError("step_limit.wrap_up_usd must be less than limits.money_usd")
    return out


def prices(settings: Settings) -> dict:
    table = tomllib.loads((paths.SPEC / "prices.toml").read_text())
    for model, body in settings.extra["prices"].items():
        table[model] = {**table.get(model, {}), **body}
    for model, p in table.items():
        for key in ("input", "output"):
            if not isinstance(p.get(key), (int, float)) or isinstance(p[key], bool) or p[key] < 0:
                raise SettingsError(f"[prices.{json.dumps(model)}] needs {key}, in dollars per million tokens")
        if any(not isinstance(p.get(key, ""), str) for key in ("base_url", "key")):
            raise SettingsError(f"[prices.{json.dumps(model)}]: base_url and key must be text")
        if not isinstance(p.get("images", True), bool):
            raise SettingsError(f"[prices.{json.dumps(model)}]: images must be true or false")
        if p.get("provider") not in ("anthropic", "openai"):
            raise SettingsError(f'[prices.{json.dumps(model)}] needs provider = "anthropic" or "openai"')
    return table
