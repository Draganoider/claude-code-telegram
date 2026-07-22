"""Markdown → Telegram-HTML conversion for streamed Claude output.

Telegram's HTML parse mode is the safe target for model-generated text: *we*
escape everything and only emit tags from Telegram's supported set
(<b> <i> <code> <pre> <a> <blockquote>). Unlike Markdown parse modes, a stray
`*` or `_` in the source can never break parsing — it's just escaped text.

Streaming-tolerant: an unclosed ``` fence (mid-stream) is rendered as an open
code block; `open_fence()` lets the renderer carry fence state across the
4096-char message rollover.
"""
from __future__ import annotations

import html
import re

_CODE_SPAN = re.compile(r"`([^`\n]+)`")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC_STAR = re.compile(r"(?<![\w*])\*(\S(?:[^*\n]*\S)?)\*(?![\w*])")
_ITALIC_UNDER = re.compile(r"(?<![\w_])_(\S(?:[^_\n]*\S)?)_(?![\w_])")
_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
_HEADING = re.compile(r"^#{1,6}\s+(.*)$")
_BULLET = re.compile(r"^(\s*)[-*]\s+(.*)$")
_NUMBERED = re.compile(r"^(\s*)(\d+[.)])\s+(.*)$")
_QUOTE = re.compile(r"^>\s?(.*)$")
_FENCE = re.compile(r"^\s*```(.*)$")


def _styles(text: str) -> str:
    """Escape, then apply inline styles to non-code text."""
    esc = html.escape(text, quote=False)
    esc = _LINK.sub(r'<a href="\2">\1</a>', esc)
    esc = _BOLD.sub(r"<b>\1</b>", esc)
    esc = _ITALIC_STAR.sub(r"<i>\1</i>", esc)
    esc = _ITALIC_UNDER.sub(r"<i>\1</i>", esc)
    return esc


def _inline(text: str) -> str:
    """Format one line: protect `code` spans, style the rest."""
    parts: list[str] = []
    pos = 0
    for m in _CODE_SPAN.finditer(text):
        parts.append(_styles(text[pos : m.start()]))
        parts.append(f"<code>{html.escape(m.group(1), quote=False)}</code>")
        pos = m.end()
    parts.append(_styles(text[pos:]))
    return "".join(parts)


def _line(line: str) -> str:
    if m := _HEADING.match(line):
        return f"<b>{_inline(m.group(1))}</b>"
    if m := _BULLET.match(line):
        return f"{m.group(1)}• {_inline(m.group(2))}"
    if m := _NUMBERED.match(line):
        return f"{m.group(1)}{m.group(2)} {_inline(m.group(3))}"
    return _inline(line)


def _fence_block(lang: str, code: str) -> str:
    esc = html.escape(code, quote=False)
    if lang:
        return f'<pre><code class="language-{html.escape(lang)}">{esc}</code></pre>'
    return f"<pre>{esc}</pre>"


def to_telegram_html(md: str) -> str:
    """Convert markdown to Telegram-HTML. Never raises; output is fully escaped."""
    out: list[str] = []
    quote_buf: list[str] = []
    in_fence = False
    fence_lang = ""
    code_buf: list[str] = []

    def flush_quote() -> None:
        if quote_buf:
            out.append(f"<blockquote>{'\n'.join(quote_buf)}</blockquote>")
            quote_buf.clear()

    for line in md.split("\n"):
        if in_fence:
            if _FENCE.match(line):
                out.append(_fence_block(fence_lang, "\n".join(code_buf)))
                in_fence, code_buf = False, []
            else:
                code_buf.append(line)
            continue
        if m := _FENCE.match(line):
            flush_quote()
            in_fence, fence_lang, code_buf = True, m.group(1).strip(), []
            continue
        if m := _QUOTE.match(line):
            quote_buf.append(_inline(m.group(1)))
            continue
        flush_quote()
        out.append(_line(line))

    flush_quote()
    if in_fence:  # unclosed fence mid-stream: render what we have
        out.append(_fence_block(fence_lang, "\n".join(code_buf)))
    return "\n".join(out)


def open_fence(md: str) -> str | None:
    """If `md` ends inside an unclosed ``` fence, return its language ('' if none).

    Used by the stream renderer to re-open the fence after a message rollover.
    """
    in_fence = False
    lang = ""
    for line in md.split("\n"):
        if m := _FENCE.match(line):
            if in_fence:
                in_fence = False
            else:
                in_fence, lang = True, m.group(1).strip()
    return lang if in_fence else None
