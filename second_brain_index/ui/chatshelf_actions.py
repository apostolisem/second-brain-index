from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QMenu, QMessageBox

from ..chatshelf import ChatShelfFolder
from ..models import ManualLocation
from ..utils import CHATSHELF_SCHEME
from .dialogs.chatshelf_dialog import ChatShelfFoldersDialog
from .dialogs.topic_picker_dialog import TopicPickerDialog


class ChatShelfMixin:
    """ChatShelf folders for MainWindow: the Sources entry and the folders no topic matched."""

    def add_chatshelf_menu_action(self, menu: QMenu) -> None:
        if not self.config.chatshelf_enabled or not self.chatshelf_folders:
            return
        if self.config.chatshelf_create_topics and not self.chatshelf_unmatched:
            # Every folder has a topic: there is nothing to list.
            return
        count = len(self.chatshelf_unmatched)
        action = menu.addAction(
            f"ChatShelf folders without a topic… ({count})"
            if count
            else "ChatShelf folders without a topic…"
        )
        action.setToolTip("Folders in ChatShelf whose name matches no topic")
        action.triggered.connect(self.show_chatshelf_dialog)

    def show_chatshelf_dialog(self) -> None:
        ChatShelfFoldersDialog(self, self).exec()

    def link_chatshelf_folder(self, folder: ChatShelfFolder) -> bool:
        """Add the folder's link to a topic the user picks; True when done.

        Stored as an added ChatShelf location, which follows the folder's id,
        so the link stays when either side is renamed.
        """
        entries = self.collect_topic_picker_entries(set())
        if not entries:
            QMessageBox.information(self, "Link to topic", "There is no topic to link to.")
            return False
        states = {key: self.topics_by_key[key].display_state for key, _label in entries}
        dialog = TopicPickerDialog(
            self, f"Link '{folder.name}' to topic", entries, states=states, accept_label="Link"
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False
        target_key = dialog.selected_key()
        if not target_key:
            return False
        self.link_store.add_location(
            ManualLocation(0, target_key, "", folder.link, CHATSHELF_SCHEME)
        )
        self.refresh_index()
        name = self.topics_by_key[target_key].name if target_key in self.topics_by_key else target_key
        self.statusBar().showMessage(f"Linked '{folder.name}' to '{name}'", 4000)
        return True
