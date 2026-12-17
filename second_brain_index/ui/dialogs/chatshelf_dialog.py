from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from ...chatshelf import ChatShelfFolder, folder_summary
from ...theme import set_prop
from ..widgets.common import role_label, secondary_button
from .common import build_shell

if TYPE_CHECKING:
    from ..main_window import MainWindow


class ChatShelfFoldersDialog(QDialog):
    """ChatShelf folders whose name matches no topic: link one, or make the topic.

    The window does the linking and creating; this only lists and asks.
    """

    def __init__(self, parent: QWidget | None, planner: "MainWindow") -> None:
        super().__init__(parent)
        self.planner = planner
        self.folders_by_id: dict[str, ChatShelfFolder] = {}

        layout = build_shell(self, "ChatShelf folders without a topic", width=640)
        layout.addWidget(
            role_label(
                "Folders in ChatShelf whose name matches no topic here. A folder"
                " is shown under the topic with the same name; link it to a topic"
                " with another name, or create the topic.",
                "body-muted",
                wrap=True,
            )
        )
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Folder", "Chats"])
        self.tree.setRootIsDecorated(False)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setMinimumHeight(260)
        self.tree.itemSelectionChanged.connect(self._update_buttons)
        self.tree.itemDoubleClicked.connect(lambda _item, _column: self.open_folder())
        layout.addWidget(self.tree)
        self.empty_label = role_label("Every ChatShelf folder has a topic.", "muted")
        layout.addWidget(self.empty_label)

        actions = QHBoxLayout()
        self.link_button = secondary_button("Link to topic…")
        self.link_button.clicked.connect(self.link)
        self.create_button = secondary_button("New topic…")
        self.create_button.clicked.connect(self.create)
        self.open_button = secondary_button("Open in ChatShelf")
        self.open_button.clicked.connect(self.open_folder)
        for button in (self.link_button, self.create_button, self.open_button):
            button.setAutoDefault(False)
            actions.addWidget(button)
        actions.addStretch(1)
        close_button = QPushButton("Close")
        set_prop(close_button, "variant", "primary")
        close_button.clicked.connect(self.accept)
        actions.addWidget(close_button)
        layout.addLayout(actions)

        self.reload()

    def reload(self) -> None:
        folders = list(self.planner.chatshelf_unmatched)
        self.folders_by_id = {folder.id: folder for folder in folders}
        self.tree.clear()
        for folder in folders:
            item = QTreeWidgetItem([folder.name, folder_summary(folder)])
            item.setData(0, Qt.ItemDataRole.UserRole, folder.id)
            item.setToolTip(0, folder.link)
            self.tree.addTopLevelItem(item)
        self.tree.resizeColumnToContents(0)
        self.tree.setVisible(bool(folders))
        self.empty_label.setVisible(not folders)
        self._update_buttons()

    def selected_folder(self) -> ChatShelfFolder | None:
        items = self.tree.selectedItems()
        if not items:
            return None
        return self.folders_by_id.get(items[0].data(0, Qt.ItemDataRole.UserRole))

    def _update_buttons(self) -> None:
        selected = self.selected_folder() is not None
        for button in (self.link_button, self.create_button, self.open_button):
            button.setEnabled(selected)

    def link(self) -> None:
        folder = self.selected_folder()
        if folder is not None and self.planner.link_chatshelf_folder(folder):
            self.reload()

    def create(self) -> None:
        folder = self.selected_folder()
        if folder is not None:
            self.planner.new_topic(name=folder.name)
            self.reload()

    def open_folder(self) -> None:
        folder = self.selected_folder()
        if folder is not None:
            self.planner.open_link(folder.link)
