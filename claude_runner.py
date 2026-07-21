"""Wraps the Claude Agent SDK: streams output and routes permissions to Telegram.

The bot layer supplies an async `request_approval` callback; when Claude wants to
use a tool that isn't auto-approved, `can_use_tool` calls it and awaits the user's
decision (an inline-button tap in Telegram). Because the permission logic reads the
live `Session` object, changing the mode from Telegram takes effect immediately.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, AsyncIterator, Awaitable, Callable

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    PermissionResultAllow,
    PermissionResultDeny,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

from state import Session

# request_approval(tool_name, input_data, tool_use_id) -> "allow" | "deny" | "always"
ApprovalFn = Callable[[str, dict[str, Any], str], Awaitable[str]]


# --- Streaming events yielded to the bot layer ---------------------------------
@dataclass
class TextEvent:
    text: str


@dataclass
class ToolEvent:
    name: str
    input: dict[str, Any]


@dataclass
class DoneEvent:
    session_id: str | None
    cost_usd: float | None
    is_error: bool


@dataclass
class ErrorEvent:
    message: str


Event = TextEvent | ToolEvent | DoneEvent | ErrorEvent


# Track the in-flight client per chat so /stop can interrupt it.
_active_clients: dict[int, ClaudeSDKClient] = {}


def _summarize_tool_input(tool_name: str, data: dict[str, Any]) -> str:
    """A short, human-readable one-liner describing a tool call."""
    if tool_name == "Bash":
        return str(data.get("command", ""))[:300]
    for key in ("file_path", "path", "pattern", "url", "query"):
        if key in data:
            return f"{key}={data[key]}"
    return ", ".join(f"{k}={v}" for k, v in list(data.items())[:3])[:300]


def _build_permission_callback(session: Session, request_approval: ApprovalFn):
    async def can_use_tool(tool_name, input_data, context):  # noqa: ANN001
        mode = session.permission_mode

        if mode == "auto":
            return PermissionResultAllow()

        if mode == "allowlist" and tool_name in session.allowed_tools:
            return PermissionResultAllow()

        # 'ask', or 'allowlist' for a non-allowlisted tool -> ask the user.
        tool_use_id = getattr(context, "tool_use_id", None) or ""
        decision = await request_approval(tool_name, dict(input_data), tool_use_id)

        if decision == "always":
            session.allowed_tools.add(tool_name)
            return PermissionResultAllow()
        if decision == "allow":
            return PermissionResultAllow()
        return PermissionResultDeny(message="Denied by user via Telegram.")

    return can_use_tool


async def run_query(
    session: Session,
    prompt: str,
    request_approval: ApprovalFn,
) -> AsyncIterator[Event]:
    """Run one user prompt through Claude, yielding streaming events."""
    options = ClaudeAgentOptions(
        cwd=session.cwd,
        model=session.model,
        permission_mode="default",  # route *everything* through can_use_tool
        can_use_tool=_build_permission_callback(session, request_approval),
        resume=session.claude_session_id,
        # The bot is the single source of truth for permissions: don't let local
        # settings files silently auto-approve tools behind our back.
        setting_sources=[],
    )

    try:
        async with ClaudeSDKClient(options=options) as client:
            _active_clients[session.chat_id] = client
            await client.query(prompt)
            async for message in client.receive_response():
                if isinstance(message, AssistantMessage):
                    for block in message.content:
                        if isinstance(block, TextBlock):
                            yield TextEvent(block.text)
                        elif isinstance(block, ToolUseBlock):
                            yield ToolEvent(
                                block.name, {"_summary": _summarize_tool_input(block.name, block.input), **block.input}
                            )
                elif isinstance(message, ResultMessage):
                    sid = getattr(message, "session_id", None)
                    if sid:
                        session.claude_session_id = sid
                    yield DoneEvent(
                        session_id=sid,
                        cost_usd=getattr(message, "total_cost_usd", None),
                        is_error=getattr(message, "is_error", False),
                    )
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # surface SDK/runtime errors to the chat
        yield ErrorEvent(f"{type(exc).__name__}: {exc}")
    finally:
        _active_clients.pop(session.chat_id, None)


async def interrupt(chat_id: int) -> bool:
    """Interrupt the in-flight Claude query for a chat, if any."""
    client = _active_clients.get(chat_id)
    if client is None:
        return False
    try:
        await client.interrupt()
        return True
    except Exception:
        return False
