import os
import re
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import ValidationError

from .models import Config


_ENV_PATTERN = re.compile(r"\$\{([A-Z_][A-Z0-9_]*)(?::-([^}]*))?\}")


def _expand_env(value: Any) -> Any:
    """Recursively expand `${VAR}` and `${VAR:-default}` in string values.

    `${VAR:-default}` follows shell semantics: an empty-string env var also
    triggers the default. This matters when docker-compose passes through
    ``VAR: ${VAR:-}`` — without this, an empty value would silently override
    the YAML default.
    """
    if isinstance(value, str):
        def repl(m: re.Match) -> str:
            var_name, default = m.group(1), m.group(2)
            env_val = os.environ.get(var_name)
            if env_val:
                return env_val
            if default is not None:
                return default
            return m.group(0)
        return _ENV_PATTERN.sub(repl, value)
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    return value


class ConfigError(RuntimeError):
    """Raised when the YAML config cannot be loaded or validated."""


_cached: Optional[Config] = None


def _default_config_path() -> Path:
    env_path = os.environ.get("EVALKIT_CONFIG")
    if env_path:
        return Path(env_path)
    return Path("/app/evalkit.config.yaml")


def load_config(path: Optional[Path] = None) -> Config:
    cfg_path = path or _default_config_path()
    if not cfg_path.exists():
        raise ConfigError(
            f"Config file not found at {cfg_path}. "
            "Set EVALKIT_CONFIG or mount evalkit.config.yaml at the default path."
        )
    try:
        raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ConfigError(f"Failed to parse YAML at {cfg_path}: {e}") from e
    if not isinstance(raw, dict):
        raise ConfigError(f"Config at {cfg_path} must be a YAML mapping at the top level.")
    raw = _expand_env(raw)
    try:
        return Config.model_validate(raw)
    except ValidationError as e:
        fields = ", ".join(".".join(str(p) for p in err["loc"]) for err in e.errors())
        raise ConfigError(
            f"Invalid configuration in {cfg_path}. Offending fields: {fields}\n{e}"
        ) from e


def get_config() -> Config:
    global _cached
    if _cached is None:
        _cached = load_config()
    return _cached


def set_config_for_testing(cfg: Config) -> None:
    """Test helper — installs a specific Config instance into the module cache."""
    global _cached
    _cached = cfg


def reset_config_for_testing() -> None:
    global _cached
    _cached = None
