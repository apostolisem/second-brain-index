"""ChatShelf's folder list (``folders.json``), read on each scan.

ChatShelf writes the file next to its library whenever its folders or chats
change: one entry per folder with its ``chatshelf://folder/<id>`` link and how
many chats it holds. A folder is shown under the topic with the same name; the
ones no topic matches are listed for the user to link or create.
"""
from __future__ import annotations

import dataclasses
import json
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from .constants import PREFIX_TO_STATE, STATE_ORDER
from .models import ManualLocation, Topic
from .utils import CHATSHELF_SCHEME, is_chatshelf_link

class ChatShelfManifestError(Exception):
    pass


@dataclass(frozen=True)
class ChatShelfFolder:
    id: str
    name: str
    link: str
    chats: int = 0
    sources: Mapping[str, int] = field(default_factory=dict, compare=False, hash=False)
    last_activity: datetime | None = None
    pinned: bool = False


@dataclass(frozen=True)
class ChatShelfMatch:
    """A folder shown under a topic; ``exact`` is False for a near-miss name."""

    folder: ChatShelfFolder
    exact: bool = True


def match_key(name: str) -> str:
    """For near-miss names: case, accents and repeated spaces do not count."""
    decomposed = unicodedata.normalize("NFKD", name)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(stripped.casefold().split())


def folder_id_of_link(url: str) -> str:
    """The folder id of a ``chatshelf://folder/<id>`` link, upper case; "" otherwise."""
    if not is_chatshelf_link(url):
        return ""
    parsed = urlparse(url.strip())
    if parsed.netloc.lower() != "folder":
        return ""
    return parsed.path.strip("/").split("/")[0].upper()


def load_chatshelf_folders(path: Path) -> list[ChatShelfFolder]:
    """Every folder the file lists; [] when ChatShelf has not written it yet."""
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as exc:
        raise ChatShelfManifestError(f"Unable to read {path.name}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ChatShelfManifestError(f"Invalid JSON in {path.name}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("folders"), list):
        raise ChatShelfManifestError(f"{path.name} has no folder list.")
    folders: list[ChatShelfFolder] = []
    for entry in data["folders"]:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        link = str(entry.get("link") or "").strip()
        if not name or not is_chatshelf_link(link):
            continue
        sources = entry.get("sources")
        folders.append(
            ChatShelfFolder(
                id=str(entry.get("id") or folder_id_of_link(link)).upper(),
                name=name,
                link=link,
                chats=_int(entry.get("chats")),
                sources={str(k): _int(v) for k, v in sources.items()}
                if isinstance(sources, dict)
                else {},
                last_activity=_date(entry.get("lastActivity")),
                pinned=bool(entry.get("pinned", False)),
            )
        )
    return folders


@dataclass(frozen=True)
class RememberedFolder:
    """Where a folder was shown last time: the topic key and the folder's name then."""

    topic: str
    name: str


@dataclass
class FolderPlacement:
    """What :func:`place_chatshelf_folders` did."""

    # Folders shown under no topic (only when topics are not created).
    unmatched: list[ChatShelfFolder] = field(default_factory=list)
    # Topic keys made for folders no topic had.
    created: list[str] = field(default_factory=list)
    # (old key, new key): a folder renamed in ChatShelf whose topic follows it;
    # the caller moves the topic's bookmarks, tags and the like.
    renamed: list[tuple[str, str]] = field(default_factory=list)
    # What to remember for the next refresh, by folder id.
    remembered: dict[str, RememberedFolder] = field(default_factory=dict)


def section_of_folder(name: str) -> str | None:
    """The PARA section a folder's "P - "/"A - "/"R - " prefix names; None without one."""
    for prefix, state in PREFIX_TO_STATE.items():
        if name.startswith(prefix):
            return state
    return None


def place_chatshelf_folders(
    topics_by_key: dict[str, Topic],
    folders: Iterable[ChatShelfFolder],
    *,
    remembered: Mapping[str, RememberedFolder] | None = None,
    linked_ids: Iterable[str] = (),
    create: bool = False,
    stored_states: Mapping[str, str] | None = None,
) -> FolderPlacement:
    """Show each ChatShelf folder under its topic, making topics where asked.

    A folder goes, in order, to:

    - nowhere here when the user linked it to a topic by hand (``linked_ids``):
      that added location shows it;
    - the topic it was under last time (``remembered``), so a rename on either
      side keeps the pair together; a topic that ChatShelf alone made follows
      a folder renamed in ChatShelf to the new name;
    - the topics of the same name, the exact name first, then one differing
      only in case, accents or spacing;
    - a new topic of its own when ``create`` is set: its section comes from a
      section the user moved it to (``stored_states``), else the "P - "/
      "A - "/"R - " prefix of its name, else it is unknown; otherwise the folder is
      returned as unmatched.

    The new topics go into ``topics_by_key`` as standalone ones (nothing on
    disk or in a list), so moving one only stores its section.
    """
    remembered = remembered or {}
    stored_states = stored_states or {}
    linked = {folder_id.upper() for folder_id in linked_ids if folder_id}
    placement = FolderPlacement()

    by_name: dict[str, list[str]] = {}
    by_loose: dict[str, list[str]] = {}

    def index(key: str, topic: Topic) -> None:
        by_name.setdefault(topic.name, []).append(key)
        by_loose.setdefault(match_key(topic.name), []).append(key)

    for key, topic in topics_by_key.items():
        topic.chatshelf_folders = []
        index(key, topic)

    def keys_named(name: str) -> list[str]:
        keys = by_name.get(name) or by_loose.get(match_key(name)) or []
        # The main hub's topic first: it is the one remembered.
        return sorted(keys, key=lambda key: topics_by_key[key].hub_key is not None)

    for folder in folders:
        if folder.id in linked:
            continue
        row = remembered.get(folder.id) if folder.id else None

        if (
            row is not None
            and row.name != folder.name
            and row.topic == row.name
            and _made_here(topics_by_key.get(row.topic))
        ):
            # Renamed in ChatShelf, and the topic was only ever the folder's
            # own: it takes the new name, or joins a topic that has it.
            target = (keys_named(folder.name) or [folder.name])[0]
            placement.renamed.append((row.topic, target))
            if row.topic in stored_states and target not in stored_states:
                stored_states = {**stored_states, target: stored_states[row.topic]}
            old = topics_by_key.pop(row.topic, None)
            if old is not None:
                for keys in (by_name.get(old.name, []), by_loose.get(match_key(old.name), [])):
                    if row.topic in keys:
                        keys.remove(row.topic)
            row = RememberedFolder(target, folder.name)

        if row is not None and row.topic in topics_by_key:
            keys = [row.topic]
        else:
            keys = keys_named(folder.name)

        if not keys:
            if not create:
                placement.unmatched.append(folder)
                continue
            # Renamed in this app since: the topic keeps the name given here.
            key = row.topic if row is not None and row.name == folder.name else folder.name
            topic = _new_topic(key, stored_states.get(key))
            topics_by_key[key] = topic
            index(key, topic)
            placement.created.append(key)
            keys = [key]

        for key in keys:
            topic = topics_by_key[key]
            topic.chatshelf_folders.append(
                ChatShelfMatch(folder, exact=topic.name == folder.name)
            )
        if folder.id:
            placement.remembered[folder.id] = RememberedFolder(keys[0], folder.name)

    placement.unmatched.sort(key=lambda folder: (folder.name.casefold(), folder.name))
    return placement


def _made_here(topic: Topic | None) -> bool:
    """A topic with no folder or list entry of its own, or none at all yet."""
    return topic is None or topic.standalone


def _new_topic(key: str, stored_state: str | None) -> Topic:
    state = stored_state or section_of_folder(key)
    return Topic(
        name=key,
        states={state} if state else set(),
        display_state=state or STATE_ORDER[0],
        section_unknown=state is None,
        standalone=True,
    )


def attach_chatshelf_folders(
    topics_by_key: Mapping[str, Topic], folders: Iterable[ChatShelfFolder]
) -> list[ChatShelfFolder]:
    """Show each folder under the topics of the same name; returns the rest.

    The topics' own added ChatShelf locations count as linked by hand.
    """
    linked_ids: set[str] = set()
    for topic in topics_by_key.values():
        for location in topic.manual_locations:
            if location.kind == CHATSHELF_SCHEME:
                linked_ids.add(folder_id_of_link(location.target))
    return place_chatshelf_folders(
        dict(topics_by_key), folders, linked_ids=linked_ids
    ).unmatched


@dataclass
class FolderLinkChanges:
    """What :func:`follow_chatshelf_folders` decided for the added folder links."""

    kept: list[ManualLocation] = field(default_factory=list)
    # Links whose folder was renamed in ChatShelf, with the new link.
    renamed: list[ManualLocation] = field(default_factory=list)
    # Links whose folder ChatShelf no longer has.
    removed: list[ManualLocation] = field(default_factory=list)


def follow_chatshelf_folders(
    locations: Iterable[ManualLocation], folders: Iterable[ChatShelfFolder]
) -> FolderLinkChanges:
    """Keep added ChatShelf folder links in step with ChatShelf's folder list.

    A link follows its folder by id: a renamed folder gets the new link (and so
    the new name), and a folder ChatShelf no longer lists drops its link. Every
    other location, chat links included, is kept as it is. The caller passes
    only a folder list ChatShelf actually wrote; with none (no file, a broken
    one, or no folders at all) nothing must be removed, so it should not call.
    """
    by_id = {folder.id: folder for folder in folders if folder.id}
    changes = FolderLinkChanges()
    for location in locations:
        folder_id = (
            folder_id_of_link(location.target) if location.kind == CHATSHELF_SCHEME else ""
        )
        if not folder_id:
            changes.kept.append(location)
            continue
        folder = by_id.get(folder_id)
        if folder is None:
            changes.removed.append(location)
        elif location.target.strip() != folder.link:
            moved = dataclasses.replace(location, target=folder.link)
            changes.renamed.append(moved)
            changes.kept.append(moved)
        else:
            changes.kept.append(location)
    return changes


def folder_summary(folder: ChatShelfFolder) -> str:
    """E.g. "14 chats · last 20 Nov 2026"."""
    noun = "chat" if folder.chats == 1 else "chats"
    text = f"{folder.chats} {noun}"
    if folder.last_activity is not None:
        day = folder.last_activity
        text += f" · last {day.day} {day.strftime('%b %Y')}"
    return text


def _int(value: object) -> int:
    try:
        return max(int(value), 0)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0


def _date(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
