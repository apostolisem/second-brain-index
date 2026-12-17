from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

CHATSHELF_SCHEME = "chatshelf"


def infer_link_type(url: str) -> str:
    value = url.strip()
    if not value:
        return "other"

    lowered = value.lower()
    if lowered.startswith("http://") or lowered.startswith("https://"):
        return "web"
    if lowered.startswith("mailto:"):
        return "email"
    if lowered.startswith("obsidian://"):
        return "obsidian"
    if lowered.startswith("file://"):
        return "file"

    parsed = urlparse(value)
    if parsed.scheme:
        return parsed.scheme

    if value.startswith("/") or value.startswith("~"):
        return "file"
    if re.match(r"^[a-zA-Z]:\\", value):
        return "file"

    if Path(value).exists():
        return "file"

    return "other"


def is_chatshelf_link(url: str) -> bool:
    """True for a ChatShelf deep link, e.g. ``chatshelf://folder/<id>?name=…``."""
    return url.strip().lower().startswith(f"{CHATSHELF_SCHEME}://")


def chatshelf_link_name(url: str) -> str:
    """The name a ChatShelf deep link carries, decoded; "" when it has none.

    Folder links use ``?name=``; chat links use ``?title=``.
    """
    if not is_chatshelf_link(url):
        return ""
    query = parse_qs(urlparse(url.strip()).query)
    for key in ("name", "title"):
        for value in query.get(key, []):
            if value.strip():
                return value.strip()
    return ""


def chatshelf_link_kind(url: str) -> str:
    """What a ChatShelf link points at ("folder", "chat", …); "" when unknown."""
    if not is_chatshelf_link(url):
        return ""
    return urlparse(url.strip()).netloc.lower()


def link_type_label(link_type: str) -> str:
    """How a stored link type is shown; known brands get their own spelling."""
    if link_type == CHATSHELF_SCHEME:
        return "ChatShelf"
    return link_type


def describe_link_type(url: str) -> str:
    """The "Detected type" text for ``url``, e.g. "ChatShelf folder" or "web"."""
    if is_chatshelf_link(url):
        kind = chatshelf_link_kind(url)
        return f"ChatShelf {kind}" if kind else "ChatShelf link"
    return infer_link_type(url)
