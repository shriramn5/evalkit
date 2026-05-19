"""Registry of check types. Built-ins register themselves at import time."""

from __future__ import annotations

from typing import Type

from .base import Check

_registry: dict[str, Type[Check]] = {}


def register_check(cls: Type[Check]) -> Type[Check]:
    if not cls.type:
        raise ValueError(f"Check class {cls.__name__} must set `type`")
    if cls.type in _registry:
        # allow re-registration (tests, hot reload) if same class
        if _registry[cls.type] is cls:
            return cls
        raise ValueError(f"Check type already registered: {cls.type}")
    _registry[cls.type] = cls
    return cls


def get_check_class(type_name: str) -> Type[Check]:
    if type_name not in _registry:
        raise KeyError(f"Unknown check type: {type_name}. Registered: {sorted(_registry)}")
    return _registry[type_name]


def all_types() -> list[str]:
    return sorted(_registry)


# Import built-in check modules so they register on first use.
def _ensure_builtins_loaded() -> None:
    # import here to avoid cycles
    from .deterministic import (  # noqa: F401
        empty_reply,
        error_present,
        forbidden_tools_absent,
        language_match,
        latency,
        negative_feedback_present,  # 004
        positive_feedback_present,  # 004
        required_tools_present,
        response_duplicate,
        tool_count,
    )


_ensure_builtins_loaded()
