from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class SessionRuntime:
    name: str
    client: Any
    dispatcher: Any
    me: Any


@dataclass(slots=True)
class Runtime:
    sessions: dict[str, SessionRuntime]
    redis: Any = None
    pool: Any = None
    repo: Any = None
    allowed_roots: tuple[Any, ...] = ()
    default_session: str | None = None

    @property
    def client(self) -> Any:
        return self.resolve().client

    @property
    def me(self) -> Any:
        return self.resolve().me

    @property
    def dispatcher(self) -> Any:
        return self.resolve().dispatcher

    def resolve(self, name: str | None = None) -> SessionRuntime:
        selected = name or self.default_session
        if selected is None and self.sessions:
            selected = next(iter(self.sessions))
        if selected not in self.sessions:
            available = ", ".join(self.sessions) or "нет"
            raise ValueError(f"Неизвестная Telegram-сессия {name!r}. Доступны: {available}")
        return self.sessions[selected]

    def name_for(self, client: Any) -> str | None:
        for session in self.sessions.values():
            if session.client is client:
                return session.name
        return None

    def session_list(self) -> list[dict[str, Any]]:
        return [
            {
                "name": session.name,
                "user_id": getattr(session.me, "id", None),
                "username": getattr(session.me, "username", None),
                "first_name": getattr(session.me, "first_name", None),
                "last_name": getattr(session.me, "last_name", None),
                "default": session.name == self.default_session,
            }
            for session in self.sessions.values()
        ]


_runtime: Runtime | None = None


def set_runtime(runtime: Runtime) -> None:
    global _runtime
    _runtime = runtime


def get_runtime() -> Runtime:
    if _runtime is None:
        raise RuntimeError("Telegram runtime is not initialized")
    return _runtime


def clear_runtime() -> None:
    global _runtime
    _runtime = None
