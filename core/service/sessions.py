from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path


_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


@dataclass(slots=True, frozen=True)
class SessionProfile:
    name: str
    phone_number: str = ""


def sessions_dir(project_root: Path) -> Path:
    return project_root / "core" / "sessions"


def session_path(project_root: Path, name: str) -> Path:
    validate_name(name)
    return sessions_dir(project_root) / name


def metadata_path(project_root: Path) -> Path:
    return project_root / "core" / "data" / "sessions.json"


def validate_name(name: str) -> str:
    name = name.strip()
    if not _NAME_RE.fullmatch(name):
        raise ValueError(
            "Имя сессии должно содержать 1–64 латинских букв, цифр, '.', '_' или '-'."
        )
    return name


def load_profiles(project_root: Path) -> list[SessionProfile]:
    path = metadata_path(project_root)
    profiles: dict[str, SessionProfile] = {}
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raw = []
        if isinstance(raw, list):
            for item in raw:
                if not isinstance(item, dict):
                    continue
                try:
                    name = validate_name(str(item.get("name", "")))
                except ValueError:
                    continue
                profiles[name] = SessionProfile(name, str(item.get("phone_number", "")))

    directory = sessions_dir(project_root)
    for file in sorted(directory.glob("*.session")):
        name = file.stem
        if _NAME_RE.fullmatch(name) and name not in profiles:
            profiles[name] = SessionProfile(name)
    return list(profiles.values())


def save_profile(project_root: Path, profile: SessionProfile) -> None:
    validate_name(profile.name)
    path = metadata_path(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    profiles = {item.name: item for item in load_profiles(project_root)}
    profiles[profile.name] = profile
    payload = [asdict(item) for item in sorted(profiles.values(), key=lambda item: item.name)]
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def existing_profiles(project_root: Path) -> list[SessionProfile]:
    return [
        profile
        for profile in load_profiles(project_root)
        if session_path(project_root, profile.name)
        .with_name(f"{profile.name}.session")
        .exists()
    ]
