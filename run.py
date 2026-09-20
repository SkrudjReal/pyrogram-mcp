from __future__ import annotations

import asyncio

import uvloop

from app import main as app_main
from core.settings import get_settings
from core.tui import select_sessions


async def main() -> None:
    settings = get_settings()
    profiles = await select_sessions(settings)
    if profiles:
        await app_main(settings, profiles)


if __name__ == "__main__":
    asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())
    asyncio.run(main())
