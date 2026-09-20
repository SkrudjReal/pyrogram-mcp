from __future__ import annotations

import asyncio
import curses
import logging
import re
from collections.abc import Callable
from contextlib import contextmanager

from pyrogram import Client, enums
from pyrogram.errors import SessionPasswordNeeded

from core.service.sessions import (
    SessionProfile,
    existing_profiles,
    save_profile,
    session_path,
    validate_name,
)
from core.settings import Settings


VISIBLE_SESSIONS = 5
MENU_ITEMS = ("Запустить", "Добавить Telegram-аккаунт", "Выйти")


class TuiCancelled(Exception):
    pass


def session_window(
    profiles: list[SessionProfile], offset: int, limit: int = VISIBLE_SESSIONS
) -> tuple[list[SessionProfile], int]:
    """Return a bounded account page and its normalized offset."""
    limit = max(1, min(VISIBLE_SESSIONS, limit))
    offset = max(0, min(offset, max(0, len(profiles) - limit)))
    return profiles[offset : offset + limit], offset


def _colors() -> dict[str, int]:
    try:
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_CYAN, -1)
        curses.init_pair(2, curses.COLOR_MAGENTA, -1)
        curses.init_pair(3, curses.COLOR_GREEN, -1)
        curses.init_pair(4, curses.COLOR_RED, -1)
        curses.init_pair(5, curses.COLOR_YELLOW, -1)
        curses.init_pair(6, curses.COLOR_WHITE, -1)
        return {name: curses.color_pair(pair) for name, pair in {
            "accent": 1,
            "brand": 2,
            "success": 3,
            "error": 4,
            "warning": 5,
            "muted": 6,
        }.items()}
    except (curses.error, OverflowError, UnicodeError):
        return {name: 0 for name in ("accent", "brand", "success", "error", "warning", "muted")}


def _put(
    stdscr: curses.window,
    row: int,
    column: int,
    value: str,
    width: int,
    attr: int = 0,
) -> None:
    height, screen_width = stdscr.getmaxyx()
    if row < 0 or row >= height or column >= screen_width - 1 or width <= 0:
        return
    available = min(width, screen_width - column - 1)
    if available <= 0:
        return
    value = value.replace("\n", " ")
    if len(value) > available:
        value = value[: max(0, available - 1)] + "…"
    try:
        stdscr.addnstr(row, column, value, available, attr)
    except (curses.error, OverflowError, UnicodeError):
        pass


def _panel(
    stdscr: curses.window,
    row: int,
    column: int,
    height: int,
    width: int,
    title: str,
    attr: int,
) -> None:
    if height < 3 or width < 8:
        return
    try:
        stdscr.attron(attr)
        stdscr.addstr(row, column, "+" + "-" * (width - 2) + "+")
        for current in range(row + 1, row + height - 1):
            stdscr.addstr(current, column, "|" + " " * (width - 2) + "|")
        stdscr.addstr(row + height - 1, column, "+" + "-" * (width - 2) + "+")
        stdscr.attroff(attr)
        _put(stdscr, row, column + 2, f" {title} ", width - 4, attr | curses.A_BOLD)
    except (curses.error, OverflowError, UnicodeError):
        pass


def _draw(
    stdscr: curses.window,
    profiles: list[SessionProfile],
    menu_index: int,
    session_index: int,
    offset: int,
    status: str,
    colors: dict[str, int],
) -> None:
    stdscr.erase()
    height, width = stdscr.getmaxyx()
    profiles_page, offset = session_window(profiles, offset)

    # Small terminals still get a useful, unclipped launcher.
    if height < 16 or width < 64:
        _put(stdscr, 0, 2, "✦ PYROGRAM-MCP", width - 4, colors["brand"] | curses.A_BOLD)
        _put(stdscr, 1, 2, "Telegram multi-account launcher", width - 4, colors["muted"])
        _put(stdscr, 3, 2, "MENU", width - 4, colors["accent"] | curses.A_BOLD)
        for index, item in enumerate(MENU_ITEMS):
            attr = colors["accent"] | curses.A_BOLD if index == menu_index else colors["muted"]
            prefix = "▸" if index == menu_index else " "
            if index == 0 and not profiles:
                attr = colors["muted"] | curses.A_DIM
            _put(stdscr, 4 + index, 2, f"{prefix} {index + 1}. {item}", width - 4, attr)
        _put(stdscr, 8, 2, f"ACCOUNTS · {len(profiles)}", width - 4, colors["brand"] | curses.A_BOLD)
        for index, profile in enumerate(profiles_page):
            current = offset + index == session_index
            attr = colors["accent"] | curses.A_BOLD if current else colors["muted"]
            _put(stdscr, 9 + index, 2, f"{'▸' if current else '·'} {profile.name}  {profile.phone_number}", width - 4, attr)
        _put(stdscr, max(0, height - 2), 2, status or "↑↓ меню · Enter выбрать · j/k аккаунты · q выход", width - 4, colors["warning"])
        stdscr.refresh()
        return

    stdscr.bkgd(" ", colors["muted"])
    _put(stdscr, 1, 3, "✦ PYROGRAM-MCP", width - 6, colors["brand"] | curses.A_BOLD)
    _put(stdscr, 1, max(3, width - 36), "KURIGRAM  ·  ASYNCIO  ·  MCP", 32, colors["muted"])
    _put(stdscr, 2, 3, "Telegram multi-account launcher", width - 6, colors["muted"])
    _put(stdscr, 3, 2, "-" * max(1, width - 4), width - 4, colors["brand"])

    body_row = 5
    body_height = max(7, height - 10)
    menu_width = 32
    gap = 3
    accounts_column = menu_width + gap
    accounts_width = max(24, width - accounts_column - 3)

    _panel(stdscr, body_row, 2, body_height, menu_width, "LAUNCHER", colors["brand"])
    _put(stdscr, body_row + 2, 5, "WORKSPACE", menu_width - 7, colors["muted"] | curses.A_BOLD)
    for index, item in enumerate(MENU_ITEMS):
        selected = index == menu_index
        disabled = index == 0 and not profiles
        if selected and not disabled:
            attr = colors["accent"] | curses.A_BOLD | curses.A_REVERSE
            prefix = "▶"
        elif selected:
            attr = colors["muted"] | curses.A_DIM | curses.A_REVERSE
            prefix = "⊘"
        else:
            attr = colors["muted"] | (curses.A_DIM if disabled else 0)
            prefix = " "
        _put(stdscr, body_row + 4 + index, 5, f"{prefix}  {item}", menu_width - 7, attr)

    _put(stdscr, body_row + body_height - 4, 5, "EVENT LOOP", menu_width - 7, colors["muted"] | curses.A_BOLD)
    _put(stdscr, body_row + body_height - 3, 5, "●  ready", menu_width - 7, colors["success"])
    _put(stdscr, body_row + body_height - 2, 5, "Kurigram clients: one loop", menu_width - 7, colors["muted"])

    _panel(
        stdscr,
        body_row,
        accounts_column,
        body_height,
        accounts_width,
        f"ACCOUNTS · {len(profiles)}",
        colors["accent"],
    )
    _put(stdscr, body_row + 2, accounts_column + 3, "AUTHORIZED TELEGRAM SESSIONS", accounts_width - 6, colors["muted"] | curses.A_BOLD)

    if not profiles:
        _put(stdscr, body_row + 6, accounts_column + 3, "No sessions yet", accounts_width - 6, colors["warning"] | curses.A_BOLD)
        _put(stdscr, body_row + 8, accounts_column + 3, "Choose “Add Telegram-account” to connect one.", accounts_width - 6, colors["muted"])
    else:
        for index, profile in enumerate(profiles_page):
            absolute = offset + index
            selected = absolute == session_index
            row = body_row + 4 + index
            attr = colors["accent"] | curses.A_BOLD if selected else colors["muted"]
            marker = "▸" if selected else "·"
            phone = profile.phone_number or "phone not saved"
            _put(stdscr, row, accounts_column + 3, f"{marker}  {absolute + 1:02d}  {profile.name}", accounts_width - 20, attr)
            _put(stdscr, row, accounts_column + accounts_width - 19, phone, 16, colors["muted"])

        first = offset + 1
        last = min(offset + VISIBLE_SESSIONS, len(profiles))
        scroll = f"{first}–{last} / {len(profiles)}" if len(profiles) > VISIBLE_SESSIONS else "all sessions visible"
        _put(stdscr, body_row + body_height - 3, accounts_column + 3, f"↕  {scroll}", accounts_width - 6, colors["muted"])
        _put(stdscr, body_row + body_height - 2, accounts_column + 3, "j/k or PageUp/PageDown to scroll", accounts_width - 6, colors["muted"])

    _put(stdscr, height - 4, 2, "-" * max(1, width - 4), width - 4, colors["brand"])
    status_attr = colors["warning"] if status else colors["muted"]
    _put(stdscr, height - 3, 3, status or "Ready · select an action to continue", width - 6, status_attr)
    _put(stdscr, height - 2, 3, "↑↓ menu   Enter select   1 start   2 add account   j/k accounts   q quit", width - 6, colors["muted"])
    _put(stdscr, height - 1, 3, "pyrogram-mcp", width - 6, colors["brand"] | curses.A_BOLD)
    stdscr.refresh()


def _safe_call(function: Callable[..., object], *args: object) -> None:
    try:
        function(*args)
    except curses.error:
        pass


@contextmanager
def _quiet_pyrogram_logs():
    logger = logging.getLogger("pyrogram")
    previous_level = logger.level
    logger.setLevel(logging.WARNING)
    try:
        yield
    finally:
        logger.setLevel(previous_level)


def _modal(
    stdscr: curses.window,
    title: str,
    hint: str,
    value: str,
    secret: bool,
    colors: dict[str, int],
) -> None:
    height, width = stdscr.getmaxyx()
    box_width = min(72, max(32, width - 8))
    box_height = 10
    row = max(1, (height - box_height) // 2)
    column = max(1, (width - box_width) // 2)
    _panel(stdscr, row, column, box_height, box_width, title, colors["brand"])
    _put(stdscr, row + 2, column + 3, hint, box_width - 6, colors["muted"])
    shown = "*" * len(value) if secret else value
    _put(
        stdscr,
        row + 5,
        column + 3,
        f"> {shown}",
        box_width - 6,
        colors["accent"] | curses.A_BOLD,
    )
    _put(
        stdscr,
        row + 7,
        column + 3,
        "Enter — продолжить   Esc — отмена",
        box_width - 6,
        colors["muted"],
    )
    _safe_call(curses.curs_set, 0)
    stdscr.refresh()


async def _prompt(
    stdscr: curses.window,
    render: Callable[[str], None],
    title: str,
    hint: str,
    colors: dict[str, int],
    *,
    secret: bool = False,
    maximum: int = 128,
) -> str:
    value = ""
    while True:
        render("")
        _modal(stdscr, title, hint, value, secret, colors)
        try:
            key = stdscr.get_wch()
        except curses.error:
            await asyncio.sleep(0.05)
            continue
        if key in ("\n", "\r") or key == curses.KEY_ENTER:
            return value.strip()
        if key in ("\x1b", "\x03"):
            raise TuiCancelled
        if key in (curses.KEY_BACKSPACE, "\b", "\x7f", 127):
            value = value[:-1]
        elif isinstance(key, str) and key.isprintable() and len(value) < maximum:
            value += key


def _normalize_phone(phone: str) -> str:
    phone = re.sub(r"[^0-9+]", "", phone)
    if phone and not phone.startswith("+"):
        phone = "+" + phone
    return phone


async def _create_session(
    settings: Settings,
    stdscr: curses.window,
    render: Callable[[str], None],
    colors: dict[str, int],
) -> tuple[SessionProfile | None, str]:
    try:
        name = validate_name(
            await _prompt(
                stdscr,
                render,
                "NEW TELEGRAM SESSION",
                "Имя сессии (латиница, цифры, _ или -)",
                colors,
                maximum=64,
            )
        )
        phone = await _prompt(
            stdscr,
            render,
            "TELEGRAM PHONE",
            f"Международный формат · Enter = {settings.app.phone_number or 'без номера по умолчанию'}",
            colors,
            maximum=32,
        )
        phone = _normalize_phone(phone or settings.app.phone_number)
        if not phone:
            return None, "Номер телефона обязателен."
    except (TuiCancelled, ValueError) as exc:
        return None, str(exc) or "Создание сессии отменено."

    profile = SessionProfile(name, phone)
    client = Client(
        str(session_path(settings.paths.project_root, name)),
        settings.app.api_id,
        settings.app.api_hash,
        phone_number=phone,
        parse_mode=enums.ParseMode.HTML,
    )
    try:
        with _quiet_pyrogram_logs():
            render("Подключаемся к Telegram…")
            authorized = await client.connect()
            if authorized:
                me = await client.get_me()
            else:
                render("Запрашиваем код Telegram…")
                sent_code = await client.send_code(phone)
                code = await _prompt(
                    stdscr,
                    render,
                    "TELEGRAM CODE",
                    "Введите код из Telegram",
                    colors,
                    maximum=16,
                )
                try:
                    me = await client.sign_in(phone, sent_code.phone_code_hash, code)
                except SessionPasswordNeeded:
                    password = await _prompt(
                        stdscr,
                        render,
                        "TWO-FACTOR PASSWORD",
                        "Введите пароль 2FA аккаунта",
                        colors,
                        secret=True,
                        maximum=128,
                    )
                    me = await client.check_password(password)
            if me is None:
                raise RuntimeError("Telegram не вернул данные аккаунта.")
            save_profile(settings.paths.project_root, profile)
            first_name = getattr(me, "first_name", "")
            return profile, f"Сессия {name} создана: {first_name}".strip()
    except TuiCancelled:
        return None, "Создание сессии отменено."
    except Exception as exc:
        return None, f"Ошибка создания сессии: {exc}"
    finally:
        with _quiet_pyrogram_logs():
            if client.is_connected:
                await client.disconnect()


async def select_sessions(settings: Settings) -> list[SessionProfile] | None:
    stdscr = curses.initscr()
    curses.noecho()
    curses.cbreak()
    stdscr.keypad(True)
    stdscr.nodelay(True)
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    profiles = existing_profiles(settings.paths.project_root)
    menu_index = 0
    session_index = 0
    offset = 0
    status = ""
    colors = _colors()

    def render(message: str = "") -> None:
        _draw(stdscr, profiles, menu_index, session_index, offset, message, colors)

    try:
        while True:
            _draw(stdscr, profiles, menu_index, session_index, offset, status, colors)
            key = stdscr.getch()
            if key == -1:
                await asyncio.sleep(0.05)
                continue
            if key in (ord("q"), ord("Q"), 27):
                return None
            if key in (curses.KEY_UP, ord("k")):
                if key == ord("k"):
                    session_index = max(0, session_index - 1)
                else:
                    menu_index = (menu_index - 1) % len(MENU_ITEMS)
            elif key in (curses.KEY_DOWN, ord("j")):
                if key == ord("j"):
                    session_index = min(max(0, len(profiles) - 1), session_index + 1)
                else:
                    menu_index = (menu_index + 1) % len(MENU_ITEMS)
            elif key == curses.KEY_PPAGE:
                session_index = max(0, session_index - VISIBLE_SESSIONS)
            elif key == curses.KEY_NPAGE:
                session_index = min(max(0, len(profiles) - 1), session_index + VISIBLE_SESSIONS)
            elif key == ord("1"):
                menu_index = 0
                key = 10
            elif key == ord("2"):
                menu_index = 1
                key = 10
            elif key in (10, 13, curses.KEY_ENTER):
                pass
            else:
                continue

            if key not in (10, 13, curses.KEY_ENTER):
                offset = session_window(profiles, offset)[1]
                if session_index < offset:
                    offset = session_index
                elif session_index >= offset + VISIBLE_SESSIONS:
                    offset = session_index - VISIBLE_SESSIONS + 1
                status = ""
                continue

            if menu_index == 0:
                profiles = existing_profiles(settings.paths.project_root)
                if profiles:
                    return profiles
                status = "Сначала добавьте хотя бы одну Telegram-сессию."
            elif menu_index == 1:
                profile, status = await _create_session(settings, stdscr, render, colors)
                profiles = existing_profiles(settings.paths.project_root)
                if profile:
                    session_index = next(
                        (index for index, item in enumerate(profiles) if item.name == profile.name),
                        max(0, len(profiles) - 1),
                    )
                    offset = session_window(profiles, session_index)[1]
            else:
                return None
    finally:
        _safe_call(curses.curs_set, 1)
        _safe_call(curses.nocbreak)
        _safe_call(stdscr.keypad, False)
        _safe_call(curses.echo)
        _safe_call(curses.endwin)
