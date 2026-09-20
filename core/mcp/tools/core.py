from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from core.mcp.errors import safe
from core.runtime import get_runtime
from core.service import telegram
from core.telegram.serialization import to_jsonable


async def _json(action: Any) -> Any:
    return to_jsonable(await action)


def register(mcp: FastMCP) -> None:
    read = ToolAnnotations(readOnlyHint=True, openWorldHint=True)
    write = ToolAnnotations(destructiveHint=False, openWorldHint=True)

    @mcp.tool(title="List Telegram sessions", annotations=read, structured_output=True)
    async def list_sessions() -> dict[str, Any]:
        """List connected Telegram accounts and the default session."""
        return await safe("list_sessions", _session_list)

    @mcp.tool(
        title="Get current Telegram account", annotations=read, structured_output=True
    )
    async def get_me(session: str | None = None) -> dict[str, Any]:
        """Return the account selected by session, or the default account."""
        return await safe(
            "get_me", lambda: _json(telegram.get_me(get_runtime().resolve(session).client))
        )

    @mcp.tool(title="List Telegram chats", annotations=read, structured_output=True)
    async def list_chats(
        chat_type: str | None = None, limit: int = 20, session: str | None = None
    ) -> dict[str, Any]:
        """List dialogs for one account. chat_type may be private, bot, group, supergroup or channel."""
        return await safe(
            "list_chats",
            lambda: _json(
                telegram.list_chats(
                    get_runtime().resolve(session).client,
                    chat_type=chat_type,
                    limit=limit,
                )
            ),
        )

    @mcp.tool(title="Get Telegram chat", annotations=read, structured_output=True)
    async def get_chat(
        chat_id: int | str, session: str | None = None
    ) -> dict[str, Any]:
        """Return metadata for a chat ID, username or supported Telegram link."""
        return await safe(
            "get_chat",
            lambda: _json(telegram.get_chat(get_runtime().resolve(session).client, chat_id)),
        )

    @mcp.tool(title="Get Telegram messages", annotations=read, structured_output=True)
    async def get_messages(
        chat_id: int | str,
        message_ids: list[int] | None = None,
        limit: int = 20,
        offset_id: int = 0,
        session: str | None = None,
    ) -> dict[str, Any]:
        """Read up to 100 messages. Batch known IDs in message_ids."""
        return await safe(
            "get_messages",
            lambda: _json(
                telegram.get_messages(
                    get_runtime().resolve(session).client,
                    chat_id,
                    ids=message_ids,
                    limit=limit,
                    offset_id=offset_id,
                )
            ),
        )

    @mcp.tool(title="Search messages in chat", annotations=read, structured_output=True)
    async def search_messages(
        chat_id: int | str,
        query: str = "",
        limit: int = 20,
        from_user: int | str | None = None,
        offset: int = 0,
        min_id: int = 0,
        max_id: int = 0,
        session: str | None = None,
    ) -> dict[str, Any]:
        """Search server-side. from_user='me' finds messages of the selected account."""
        return await safe(
            "search_messages",
            lambda: _json(
                telegram.search_messages(
                    get_runtime().resolve(session).client,
                    chat_id,
                    query,
                    limit=limit,
                    from_user=from_user,
                    offset=offset,
                    min_id=min_id,
                    max_id=max_id,
                )
            ),
        )

    @mcp.tool(
        title="Search messages globally", annotations=read, structured_output=True
    )
    async def search_global(
        query: str, limit: int = 20, session: str | None = None
    ) -> dict[str, Any]:
        """Search the public Telegram message index for one account."""
        return await safe(
            "search_global",
            lambda: _json(
                telegram.search_global(get_runtime().resolve(session).client, query, limit=limit)
            ),
        )

    @mcp.tool(
        title="Resolve Telegram username", annotations=read, structured_output=True
    )
    async def resolve_username(
        username: str, session: str | None = None
    ) -> dict[str, Any]:
        """Resolve a username to a serialized Telegram user or chat."""
        return await safe(
            "resolve_username",
            lambda: _json(
                telegram.resolve_username(get_runtime().resolve(session).client, username)
            ),
        )

    @mcp.tool(title="Send Telegram message", annotations=write, structured_output=True)
    async def send_message(
        chat_id: int | str,
        text: str,
        reply_to_message_id: int | None = None,
        message_thread_id: int | None = None,
        disable_notification: bool | None = None,
        session: str | None = None,
    ) -> dict[str, Any]:
        """Send a text message from the selected account."""
        return await safe(
            "send_message",
            lambda: _json(
                telegram.send_message(
                    get_runtime().resolve(session).client,
                    chat_id,
                    text,
                    reply_to_message_id=reply_to_message_id,
                    message_thread_id=message_thread_id,
                    disable_notification=disable_notification,
                )
            ),
        )

    @mcp.tool(title="Edit Telegram message", annotations=write, structured_output=True)
    async def edit_message(
        chat_id: int | str,
        message_id: int,
        text: str,
        session: str | None = None,
    ) -> dict[str, Any]:
        """Edit a message sent by the selected account."""
        return await safe(
            "edit_message",
            lambda: _json(
                telegram.edit_message(
                    get_runtime().resolve(session).client, chat_id, message_id, text
                )
            ),
        )

    @mcp.tool(
        title="Delete Telegram messages", annotations=write, structured_output=True
    )
    async def delete_messages(
        chat_id: int | str,
        message_ids: int | list[int],
        revoke: bool = True,
        session: str | None = None,
    ) -> dict[str, Any]:
        """Delete one or more messages from the selected account."""
        return await safe(
            "delete_messages",
            lambda: telegram.delete_messages(
                get_runtime().resolve(session).client,
                chat_id,
                message_ids,
                revoke=revoke,
            ),
        )

    @mcp.tool(
        title="Forward Telegram messages", annotations=write, structured_output=True
    )
    async def forward_messages(
        chat_id: int | str,
        from_chat_id: int | str,
        message_ids: int | list[int],
        session: str | None = None,
    ) -> dict[str, Any]:
        """Forward messages from the selected account."""
        return await safe(
            "forward_messages",
            lambda: _json(
                telegram.forward_messages(
                    get_runtime().resolve(session).client,
                    chat_id,
                    from_chat_id,
                    message_ids,
                )
            ),
        )

    @mcp.tool(title="Copy Telegram message", annotations=write, structured_output=True)
    async def copy_message(
        chat_id: int | str,
        from_chat_id: int | str,
        message_id: int,
        caption: str | None = None,
        session: str | None = None,
    ) -> dict[str, Any]:
        """Copy a message without linking it to the source."""
        return await safe(
            "copy_message",
            lambda: _json(
                telegram.copy_message(
                    get_runtime().resolve(session).client,
                    chat_id,
                    from_chat_id,
                    message_id,
                    caption=caption,
                )
            ),
        )

    @mcp.tool(
        title="Mark Telegram chat as read", annotations=write, structured_output=True
    )
    async def mark_as_read(
        chat_id: int | str, session: str | None = None
    ) -> dict[str, Any]:
        """Mark the chat history as read for the selected account."""
        return await safe(
            "mark_as_read",
            lambda: telegram.mark_as_read(get_runtime().resolve(session).client, chat_id),
        )

    @mcp.tool(title="Get message context", annotations=read, structured_output=True)
    async def get_message_context(
        chat_id: int | str,
        message_id: int,
        context_size: int = 10,
        session: str | None = None,
    ) -> dict[str, Any]:
        """Return nearby messages around a target message."""
        return await safe(
            "get_message_context",
            lambda: _json(
                telegram.get_message_context(
                    get_runtime().resolve(session).client,
                    chat_id,
                    message_id,
                    context_size=context_size,
                )
            ),
        )

    @mcp.tool(title="Get chat context", annotations=read, structured_output=True)
    async def get_chat_context(
        chat_id: int | str, limit: int = 20, session: str | None = None
    ) -> dict[str, Any]:
        """Return chat metadata and recent messages for one account."""
        return await safe(
            "get_chat_context",
            lambda: _chat_context(get_runtime().resolve(session).client, chat_id, limit),
        )


async def _chat_context(client: Any, chat_id: int | str, limit: int) -> dict[str, Any]:
    chat = await telegram.get_chat(client, chat_id)
    messages = await telegram.get_messages(client, chat_id, limit=limit)
    return {"chat": to_jsonable(chat), "messages": to_jsonable(messages)}


async def _session_list() -> dict[str, Any]:
    runtime = get_runtime()
    return {"default_session": runtime.default_session, "sessions": runtime.session_list()}
