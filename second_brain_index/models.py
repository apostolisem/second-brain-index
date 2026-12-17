from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from .utils import CHATSHELF_SCHEME, chatshelf_link_name


@dataclass(frozen=True)
class TopicLocation:
    source: str
    state: str
    path: Path


@dataclass
class ManualLink:
    id: int
    topic_name: str
    link_name: str
    url: str
    link_type: str
    title: str = ""

    @property
    def searchable_title(self) -> str:
        cleaned = self.title.strip()
        return cleaned if cleaned else self.link_name


@dataclass
class ManualLocation:
    """A user-added place for a topic: a URL or a folder path. Link only."""

    id: int
    topic_name: str
    label: str
    target: str
    kind: str

    @property
    def display_label(self) -> str:
        cleaned = self.label.strip()
        if cleaned:
            return cleaned
        target = self.target.strip()
        if self.kind == "file":
            name = Path(target.rstrip("/\\")).name
            return name or target
        if self.kind == CHATSHELF_SCHEME:
            return chatshelf_link_name(target) or "ChatShelf"
        return urlparse(target).netloc or target

    @property
    def source_label(self) -> str:
        if self.kind == "file":
            return "Folder"
        if self.kind == CHATSHELF_SCHEME:
            return "ChatShelf"
        return "Link"


@dataclass
class Topic:
    name: str
    locations: list[TopicLocation] = field(default_factory=list)
    manual_links: list[ManualLink] = field(default_factory=list)
    manual_locations: list[ManualLocation] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    onenote_paths: list[str] = field(default_factory=list)
    outlook_paths: list[str] = field(default_factory=list)
    plm_paths: list[str] = field(default_factory=list)
    states: set[str] = field(default_factory=set)
    display_state: str = ""
    has_inconsistency: bool = False
    # Only in lists whose entries name no PARA section and whose name has no
    # P/A/R prefix: display_state is a default, not something it said.
    section_unknown: bool = False
    pinned_rank: int | None = None
    hub_key: str | None = None
    # Made only of the user's own links and folders; kept in the store.
    standalone: bool = False
    # ChatShelf folders of the same name (chatshelf.ChatShelfMatch), from its folders.json.
    chatshelf_folders: list = field(default_factory=list)
