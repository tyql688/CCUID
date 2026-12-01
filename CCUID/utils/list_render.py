from __future__ import annotations

import re
from html import escape
from dataclasses import dataclass

from gsuid_core.bot import Bot
from gsuid_core.segment import MessageSegment

from .render import ChatBlock, ImageContext, render_to_pngs, build_html_body, engine_icon_url
from ..cc_config.cc_config import CCUIDConfig

_LIST_IMAGE_MAX_WIDTH = 720
_MARKDOWN_SPECIAL_RE = re.compile(r"([\\`*_{}\[\]()#+\-.!]|:(?=//))")
_BACKTICK_RUN_RE = re.compile(r"`+")
_URL_RE = re.compile(r"[a-z][a-z0-9+.-]*://\S+", re.IGNORECASE)


@dataclass(slots=True, frozen=True)
class RecordField:
    label: str
    value: object | None
    code: bool = False


@dataclass(slots=True, frozen=True)
class RecordItem:
    title: str
    fields: tuple[RecordField, ...]


def markdown_code(text: str) -> str:
    longest = max((len(m.group(0)) for m in _BACKTICK_RUN_RE.finditer(text)), default=0)
    fence = "`" * (longest + 1)
    outer_spaces = text.startswith(" ") and text.endswith(" ") and not text.isspace()
    if text.startswith("`") or text.endswith("`") or outer_spaces:
        text = f" {text} "
    return f"{fence}{text}{fence}"


def _md_text(value: object | None, *, code: bool = False) -> str:
    text = "" if value is None else str(value)
    if text in ("", "-"):
        return "-"
    text = text.replace("\n", " / ")
    if code:
        return markdown_code(text)
    if _URL_RE.fullmatch(text):
        text = markdown_code(text)
    else:
        text = _MARKDOWN_SPECIAL_RE.sub(r"\\\1", escape(text, quote=False))
    return text.replace("|", "\\|")


def markdown_table(headers: list[str], rows: list[list[object | None]]) -> str:
    head = "| " + " | ".join(_md_text(h) for h in headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(_md_text(v) for v in row) + " |" for row in rows]
    return "\n".join([head, sep, *body])


def markdown_records(title: str, records: list[RecordItem], *, footer: str | None = None) -> str:
    lines = [f"## {_md_text(title)}", ""]
    for record in records:
        lines.append(f"### {_md_text(record.title)}")
        for field in record.fields:
            value = _md_text(field.value, code=field.code)
            lines.append(f"- **{_md_text(field.label)}**：{value}")
        lines.append("")
    if footer:
        lines.append(_md_text(footer))
    return "\n".join(lines).strip()


async def send_markdown_image(
    bot: Bot,
    markdown: str,
    *,
    display: str,
    engine_name: str | None = None,
) -> bool:
    icon_url = engine_icon_url(engine_name) if engine_name else None
    body_html = build_html_body(
        [ChatBlock("agent_md", markdown)],
        ImageContext(engine_display=display, icon_url=icon_url, render_style="list"),
    )
    scale = int(CCUIDConfig.get_config("RenderScale").data)
    imgs = await render_to_pngs(body_html, max_width=_LIST_IMAGE_MAX_WIDTH, scale=scale)
    if not imgs:
        return False
    for img in imgs:
        await bot.send(MessageSegment.image(img))
    return True


async def send_markdown_image_or_text(
    bot: Bot,
    markdown: str,
    *,
    display: str,
    engine_name: str | None = None,
) -> None:
    if not await send_markdown_image(bot, markdown, display=display, engine_name=engine_name):
        await bot.send(markdown)
