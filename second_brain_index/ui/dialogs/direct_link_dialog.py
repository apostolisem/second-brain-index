from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QLineEdit, QMessageBox, QWidget

from ...utils import describe_link_type, is_chatshelf_link
from .common import add_actions, add_field, build_shell, note_label


class DirectLinkDialog(QDialog):
    """Set what a OneNote, Outlook or PLM location opens when clicked."""

    def __init__(self, parent: QWidget | None, source_name: str, url: str = "") -> None:
        super().__init__(parent)
        layout = build_shell(self, f"Direct link for {source_name}")

        self.source_name = source_name
        # Set when the user chose to keep a pasted ChatShelf link as a
        # location of its own rather than as this source's direct link.
        self.as_location = False
        self.url_edit = QLineEdit(url)
        self.url_edit.setPlaceholderText("https://, onenote:, obsidian://")
        add_field(layout, "URL", self.url_edit)

        layout.addWidget(
            note_label(
                "Clicking this location opens this link instead of the"
                f" {source_name} home page."
            )
        )

        self.buttons = add_actions(self, layout, "Save")
        self.resize(self.minimumWidth() + 80, self.sizeHint().height())
        self.url_edit.setFocus()

    def accept(self) -> None:
        url = self.url_edit.text().strip()
        if not url:
            QMessageBox.warning(self, "Missing data", "A URL is required.")
            return
        if is_chatshelf_link(url):
            # A ChatShelf link opens ChatShelf, never this source's folder.
            answer = QMessageBox.question(
                self,
                f"Direct link for {self.source_name}",
                f"This is a {describe_link_type(url)} link: it opens ChatShelf,"
                f" not the {self.source_name} folder.\n\n"
                "Add it to this topic as a ChatShelf location instead?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Yes,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.as_location = True
        super().accept()

    def value(self) -> str:
        return self.url_edit.text().strip()
