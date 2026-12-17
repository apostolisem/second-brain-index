"""Keeps the iPhone app's snapshot (sbh.json) in step with the window."""
from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import quote

from PyQt6.QtCore import QTimer

from ..indexer import SOURCE_SPECS
from ..mobile_snapshot import write_snapshot
from ..models import Topic, TopicLocation

# A change waits this long, so a burst of edits makes one write.
WRITE_DELAY_MS = 1500
# How often the store is checked for edits made since the last write.
STORE_POLL_MS = 3000

FOLDER_SOURCES = {"filesystem": "Filesystem", "obsidian": "Obsidian"}


class MobileSnapshotMixin:
    def _setup_mobile_snapshot(self) -> None:
        if self.config.mobile_snapshot_dir is None:
            return
        self._mobile_store_changes = self.link_store.connection.total_changes
        poll = QTimer(self)
        poll.setInterval(STORE_POLL_MS)
        poll.timeout.connect(self._poll_store_for_snapshot)
        poll.start()
        self._mobile_poll_timer = poll

    def _poll_store_for_snapshot(self) -> None:
        changes = self.link_store.connection.total_changes
        if changes != getattr(self, "_mobile_store_changes", changes):
            self.schedule_mobile_snapshot()
        self._mobile_store_changes = changes

    def schedule_mobile_snapshot(self) -> None:
        if self.config.mobile_snapshot_dir is None or getattr(self, "_closed", False):
            return
        timer = getattr(self, "_mobile_write_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(WRITE_DELAY_MS)
            timer.timeout.connect(self.write_mobile_snapshot)
            self._mobile_write_timer = timer
        timer.start()

    def write_mobile_snapshot(self) -> bool:
        directory = self.config.mobile_snapshot_dir
        if directory is None:
            return False
        try:
            return write_snapshot(directory, self.mobile_snapshot_body())
        except OSError as exc:
            self.statusBar().showMessage(f"Couldn't write the phone snapshot: {exc}", 8000)
            return False

    def mobile_snapshot_body(self) -> dict[str, Any]:
        hubs: list[dict[str, Any]] = [{"key": None, "name": "Second Brain"}]
        for key in sorted(self.hubs_by_project_key, key=str.casefold):
            topic = self.topics_by_key.get(key)
            hubs.append({"key": key, "name": topic.name if topic else key})
        topics = [
            self._mobile_topic(topic)
            for topic in sorted(
                self.topics_by_key.values(),
                key=lambda item: (item.hub_key or "", item.name.casefold(), item.name),
            )
        ]
        return {"hubs": hubs, "topics": topics}

    def _mobile_topic(self, topic: Topic) -> dict[str, Any]:
        locations: list[dict[str, Any]] = []
        for source, label in FOLDER_SOURCES.items():
            for location in sorted(
                (loc for loc in topic.locations if loc.source == source),
                key=lambda loc: str(loc.path).casefold(),
            ):
                entry: dict[str, Any] = {
                    "source": label,
                    "section": location.state,
                    "path": self.display_location_path(location),
                }
                url = self._mobile_obsidian_url(location) if source == "obsidian" else None
                if url:
                    entry["url"] = url
                locations.append(entry)
        hub = self.hub_for_topic(topic)
        for spec in SOURCE_SPECS:
            paths = spec.paths_of(topic)
            if not paths:
                continue
            url = self.find_manual_link_url(topic, spec.attr) or spec.base_url(hub) or ""
            for path in paths:
                entry = {
                    "source": spec.name,
                    "section": topic.display_state,
                    "path": self.display_source_path(topic, path),
                }
                if url:
                    entry["url"] = url
                locations.append(entry)
        own = [
            {
                "label": location.label.strip(),
                "kind": location.kind,
                "target": _short_path(location.target)
                if location.kind == "file"
                else location.target,
            }
            for location in sorted(
                topic.manual_locations,
                key=lambda loc: (loc.display_label.casefold(), loc.target),
            )
        ]
        bookmarks = [
            {
                "name": link.link_name,
                "title": link.title,
                "url": link.url,
                "type": link.link_type,
            }
            for link in self.visible_bookmarks(topic)
        ]
        folders = [
            {"id": match.folder.id, "name": match.folder.name, "exact": match.exact}
            for match in sorted(
                topic.chatshelf_folders,
                key=lambda item: (item.folder.name.casefold(), item.folder.id),
            )
        ]
        return {
            "name": topic.name,
            "hub": topic.hub_key,
            "section": topic.display_state,
            "sectionUnknown": topic.section_unknown,
            "inconsistent": topic.has_inconsistency,
            "states": sorted(topic.states),
            "pinnedRank": topic.pinned_rank,
            "standalone": topic.standalone,
            "tags": list(topic.tags),
            "locations": locations,
            "ownLocations": own,
            "bookmarks": bookmarks,
            "chatshelfFolders": folders,
        }

    def _mobile_obsidian_url(self, location: TopicLocation) -> str | None:
        """Opens the topic's note in its vault, as a click on the Mac does.

        Obsidian has no link to a folder, so the link names the note the Mac
        app would open for the folder (its folder note, or else its first
        note). A folder without notes opens the vault.
        """
        path = Path(location.path).expanduser().resolve()
        vault = self.obsidian_vault_for(path)
        if vault is None:
            return None
        root, name = vault
        url = f"obsidian://open?vault={quote(name, safe='')}"
        note = self.select_markdown_file(path) if path.is_dir() else path
        if note is None or not note.is_relative_to(root):
            return url
        relative = note.relative_to(root).as_posix()
        return f"{url}&file={quote(relative, safe='')}"


def _short_path(target: str) -> str:
    """A folder you added, as its parent's name and its own: no home folder."""
    path = Path(target.strip()).expanduser()
    if path.parent.name:
        return f"{path.parent.name} / {path.name}"
    return path.name or target
