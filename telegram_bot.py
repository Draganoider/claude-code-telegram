"""Telegram front-end: chat handlers, the live control panel, and permission buttons."""
from __future__ import annotations

import asyncio
import html
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import claude_runner
import config
import md_render
from state import PERMISSION_MODES, Session, SessionStore

STORE = SessionStore()

# Pending permission requests: approval_id -> Future resolved by a button tap.
_pending: dict[str, asyncio.Future[str]] = {}
_approval_counter = 0

TG_LIMIT = 4000  # stay under Telegram's 4096-char hard cap
APPROVAL_TIMEOUT_S = 300


# --- auth ----------------------------------------------------------------------
def _authorized(update: Update) -> bool:
    user = update.effective_user
    return config.is_authorized(user.id if user else None)


async def _deny(update: Update) -> None:
    if update.effective_message:
        await update.effective_message.reply_text(
            "⛔ Not authorized. Ask the bot owner to add your Telegram user ID."
        )


# --- control panel -------------------------------------------------------------
def _panel_markup(session: Session) -> InlineKeyboardMarkup:
    def mode_btn(mode: str) -> InlineKeyboardButton:
        mark = "✅ " if session.permission_mode == mode else ""
        return InlineKeyboardButton(f"{mark}{mode}", callback_data=f"set:mode:{mode}")

    rows = [
        [mode_btn(m) for m in PERMISSION_MODES],
        [
            InlineKeyboardButton("🆕 New session", callback_data="act:new"),
            InlineKeyboardButton("🔄 Refresh", callback_data="act:refresh"),
        ],
    ]
    return InlineKeyboardMarkup(rows)


async def _send_panel(update: Update, session: Session) -> None:
    text = "⚙️ *Control panel*\n\n" + session.summary()
    msg = update.effective_message
    if update.callback_query:
        try:
            await update.callback_query.edit_message_text(
                text, parse_mode=ParseMode.MARKDOWN, reply_markup=_panel_markup(session)
            )
        except BadRequest:
            pass
    else:
        await msg.reply_text(
            text, parse_mode=ParseMode.MARKDOWN, reply_markup=_panel_markup(session)
        )


# --- commands ------------------------------------------------------------------
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not _authorized(update):
        return await _deny(update)
    await update.effective_message.reply_text(
        "🤖 *Claude remote control*\n\n"
        "Send me any message and I'll run it through Claude Code in your project.\n\n"
        "*Commands*\n"
        "/settings – open the control panel\n"
        "/cwd <path> – change the working directory\n"
        "/model <name> – change the model\n"
        "/new – start a fresh Claude session\n"
        "/stop – interrupt the current run\n"
        "/help – this message",
        parse_mode=ParseMode.MARKDOWN,
    )


async def cmd_settings(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not _authorized(update):
        return await _deny(update)
    await _send_panel(update, STORE.get(update.effective_chat.id))


async def cmd_cwd(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not _authorized(update):
        return await _deny(update)
    session = STORE.get(update.effective_chat.id)
    if not ctx.args:
        return await update.effective_message.reply_text(f"Current dir: {session.cwd}")
    path = " ".join(ctx.args)
    if not Path(path).is_dir():
        return await update.effective_message.reply_text(f"⚠️ Not a directory: {path}")
    session.cwd = str(Path(path).resolve())
    await update.effective_message.reply_text(f"✅ Working dir set to:\n{session.cwd}")


async def cmd_model(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not _authorized(update):
        return await _deny(update)
    session = STORE.get(update.effective_chat.id)
    if not ctx.args:
        return await update.effective_message.reply_text(
            f"Current model: {session.model or 'default'}"
        )
    session.model = ctx.args[0]
    await update.effective_message.reply_text(f"✅ Model set to: {session.model}")


async def cmd_new(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not _authorized(update):
        return await _deny(update)
    STORE.reset(update.effective_chat.id)
    await update.effective_message.reply_text("🆕 Started a fresh Claude session.")


async def cmd_stop(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not _authorized(update):
        return await _deny(update)
    ok = await claude_runner.interrupt(update.effective_chat.id)
    await update.effective_message.reply_text(
        "🛑 Interrupted." if ok else "Nothing is running."
    )


# --- callback queries (control panel + permission buttons) ---------------------
async def on_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not _authorized(update):
        return await update.callback_query.answer("Not authorized", show_alert=True)

    query = update.callback_query
    data = query.data or ""
    session = STORE.get(update.effective_chat.id)

    if data.startswith("perm:"):
        _, approval_id, decision = data.split(":", 2)
        fut = _pending.get(approval_id)
        if fut and not fut.done():
            fut.set_result(decision)
        label = {"allow": "✅ Allowed", "deny": "⛔ Denied", "always": "✅ Always allowed"}
        await query.answer(label.get(decision, "OK"))
        try:
            await query.edit_message_text(
                (query.message.text or "") + f"\n\n→ {label.get(decision, decision)}"
            )
        except BadRequest:
            pass
        return

    if data == "act:new":
        STORE.reset(update.effective_chat.id)
        await query.answer("New session")
        return await _send_panel(update, STORE.get(update.effective_chat.id))

    if data == "act:refresh":
        await query.answer("Refreshed")
        return await _send_panel(update, session)

    if data.startswith("set:mode:"):
        mode = data.split(":", 2)[2]
        if mode in PERMISSION_MODES:
            session.permission_mode = mode
        await query.answer(f"Mode: {session.permission_mode}")
        return await _send_panel(update, session)

    await query.answer()


# --- the permission bridge -----------------------------------------------------
def _make_request_approval(app: Application, chat_id: int):
    async def request_approval(tool_name, input_data, tool_use_id) -> str:
        global _approval_counter
        _approval_counter += 1
        approval_id = str(_approval_counter)

        loop = asyncio.get_event_loop()
        fut: asyncio.Future[str] = loop.create_future()
        _pending[approval_id] = fut

        # The raw SDK input has no _summary (that's only on ToolEvents) —
        # summarize here so the card shows *what* is being approved.
        summary = claude_runner.summarize_tool_input(tool_name, input_data)
        body = (
            "🔐 <b>Permission request</b>\n"
            f"Tool: <code>{html.escape(tool_name)}</code>\n"
        )
        if summary:
            body += f"<pre>{html.escape(summary, quote=False)}</pre>"

        keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("✅ Allow", callback_data=f"perm:{approval_id}:allow"),
                    InlineKeyboardButton("⛔ Deny", callback_data=f"perm:{approval_id}:deny"),
                ],
                [InlineKeyboardButton(f"✅ Always allow {tool_name}", callback_data=f"perm:{approval_id}:always")],
            ]
        )
        try:
            await app.bot.send_message(
                chat_id, body, parse_mode=ParseMode.HTML, reply_markup=keyboard
            )
        except BadRequest:  # never strand the run waiting on a card that failed to send
            await app.bot.send_message(
                chat_id, f"🔐 Permission request\nTool: {tool_name}\n{summary}",
                reply_markup=keyboard,
            )

        try:
            return await asyncio.wait_for(fut, timeout=APPROVAL_TIMEOUT_S)
        except asyncio.TimeoutError:
            return "deny"
        finally:
            _pending.pop(approval_id, None)

    return request_approval


# --- streaming a run to Telegram ----------------------------------------------
class _Placeholder:
    """The single '🤔 …' message sent at run start.

    Whichever stream produces content first (tool status or text) *claims* it and
    edits it in place — so the chat order matches the actual event order instead
    of being fixed at run start. If nothing claims it (e.g. an immediate error),
    it is deleted at the end of the run.
    """

    def __init__(self, app: Application, chat_id: int) -> None:
        self.app = app
        self.chat_id = chat_id
        self.message_id: int | None = None

    async def send(self) -> None:
        msg = await self.app.bot.send_message(self.chat_id, "🤔 …")
        self.message_id = msg.message_id

    def claim(self) -> int | None:
        mid, self.message_id = self.message_id, None
        return mid

    async def cleanup(self) -> None:
        if self.message_id is not None:
            try:
                await self.app.bot.delete_message(self.chat_id, self.message_id)
            except BadRequest:
                pass
            self.message_id = None


class _StreamRenderer:
    """Edits one live message as Claude streams, chunking past Telegram's cap.

    Streamed markdown is converted to Telegram-HTML (md_render, ADR-008); if
    Telegram still rejects the entities, we fall back to plain text — a run must
    never die on a formatting problem.
    """

    def __init__(self, app: Application, chat_id: int, placeholder: _Placeholder) -> None:
        self.app = app
        self.chat_id = chat_id
        self.placeholder = placeholder
        self.buffer = ""
        self.message_id: int | None = None

    async def _edit(self, raw: str) -> None:
        if self.message_id is None:
            self.message_id = self.placeholder.claim()
            if self.message_id is None:
                msg = await self.app.bot.send_message(self.chat_id, "…")
                self.message_id = msg.message_id
        try:
            await self.app.bot.edit_message_text(
                md_render.to_telegram_html(raw) or "…",
                chat_id=self.chat_id,
                message_id=self.message_id,
                parse_mode=ParseMode.HTML,
            )
        except BadRequest as exc:
            if "not modified" in str(exc).lower():
                return
            try:  # converter produced something Telegram rejects — send plain
                await self.app.bot.edit_message_text(
                    raw or "…", chat_id=self.chat_id, message_id=self.message_id
                )
            except BadRequest:
                pass

    async def add_text(self, text: str) -> None:
        self.buffer += text
        # One TextEvent can be arbitrarily large: split into as many full
        # messages as needed (preferring newline boundaries), finalizing each
        # and re-opening an unclosed code fence in the next chunk.
        while len(self.buffer) > TG_LIMIT:
            cut = self.buffer.rfind("\n", TG_LIMIT // 2, TG_LIMIT)
            if cut == -1:
                cut = TG_LIMIT
            head, rest = self.buffer[:cut], self.buffer[cut:].lstrip("\n")
            fence = md_render.open_fence(head)
            await self._edit(head)
            self.message_id = None  # next edit rolls over to a fresh message
            self.buffer = (f"```{fence}\n" if fence is not None else "") + rest
        if self.buffer:
            await self._edit(self.buffer)

    async def note(self, text: str) -> None:
        await self.app.bot.send_message(self.chat_id, text)


class _ToolStatus:
    """One status message per run listing tool calls, edited in place.

    Replaces the old one-message-per-tool-call spam: a 20-tool run produces a
    single notification instead of 20.
    """

    MAX_LINES = 25

    def __init__(self, app: Application, chat_id: int, placeholder: _Placeholder) -> None:
        self.app = app
        self.chat_id = chat_id
        self.placeholder = placeholder
        self.lines: list[str] = []
        self.hidden = 0  # lines trimmed once MAX_LINES is exceeded
        self.message_id: int | None = None

    def _text(self) -> str:
        head = f"🔧 <b>Tools</b> ({len(self.lines) + self.hidden})\n"
        if self.hidden:
            head += f"… {self.hidden} earlier\n"
        return head + "\n".join(self.lines)

    async def add(self, name: str, summary: str) -> None:
        detail = f" — <code>{html.escape(summary[:150], quote=False)}</code>" if summary else ""
        self.lines.append(f"{name}{detail}")
        if len(self.lines) > self.MAX_LINES:
            self.lines.pop(0)
            self.hidden += 1
        try:
            if self.message_id is None:
                self.message_id = self.placeholder.claim()
            if self.message_id is None:
                msg = await self.app.bot.send_message(
                    self.chat_id, self._text(), parse_mode=ParseMode.HTML
                )
                self.message_id = msg.message_id
            else:
                await self.app.bot.edit_message_text(
                    self._text(),
                    chat_id=self.chat_id,
                    message_id=self.message_id,
                    parse_mode=ParseMode.HTML,
                )
        except BadRequest:
            pass  # never let a status-display hiccup kill the run


async def on_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not _authorized(update):
        return await _deny(update)

    session = STORE.get(update.effective_chat.id)
    if session.busy:
        return await update.effective_message.reply_text(
            "⏳ Still working on the previous message. /stop to interrupt."
        )

    prompt = update.effective_message.text or ""
    session.busy = True
    placeholder = _Placeholder(ctx.application, session.chat_id)
    await placeholder.send()
    renderer = _StreamRenderer(ctx.application, session.chat_id, placeholder)
    tools = _ToolStatus(ctx.application, session.chat_id, placeholder)
    request_approval = _make_request_approval(ctx.application, session.chat_id)

    try:
        async for event in claude_runner.run_query(session, prompt, request_approval):
            if isinstance(event, claude_runner.TextEvent):
                await renderer.add_text(event.text)
            elif isinstance(event, claude_runner.ToolEvent):
                await tools.add(event.name, event.input.get("_summary", ""))
            elif isinstance(event, claude_runner.DoneEvent):
                if event.cost_usd:
                    await renderer.note(f"💰 ${event.cost_usd:.4f}")
            elif isinstance(event, claude_runner.ErrorEvent):
                await renderer.note(f"⚠️ {event.message}")
    finally:
        session.busy = False
        await placeholder.cleanup()


def build_application() -> Application:
    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_start))
    app.add_handler(CommandHandler("settings", cmd_settings))
    app.add_handler(CommandHandler("cwd", cmd_cwd))
    app.add_handler(CommandHandler("model", cmd_model))
    app.add_handler(CommandHandler("new", cmd_new))
    app.add_handler(CommandHandler("stop", cmd_stop))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    return app
