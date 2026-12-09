"""Extract pages: pull chosen pages out of the open PDF into a new PDF, without saving a copy first.
The new PDF opens in its own window (or tab) unsaved, or is saved straight to a file. The pages can also be
taken out of the original (a normal change there: Ctrl+Z puts them back)."""
import re

from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QRadioButton,
                               QVBoxLayout)

from .popups import APP_NAME


def parse_pages(text, count):
    """"1-3, 7, 10-" -> sorted 0-based page indexes. Raises ValueError with a message to show."""
    pages = set()
    text = re.sub(r"\s*-\s*", "-", text.replace("\u2013", "-").replace("\u2014", "-").strip())
    for p in (p for p in re.split(r"[,;\s]+", text) if p):
        m = re.fullmatch(r"(\d*)-(\d*)|(\d+)", p)
        if not m or p == "-":
            raise ValueError(f"\"{p}\" isn't a page number. Use numbers like 1-3, 7.")
        if m.group(3):
            a = b = int(m.group(3))
        else:
            a = int(m.group(1)) if m.group(1) else 1
            b = int(m.group(2)) if m.group(2) else count
        if a > b:
            a, b = b, a
        if a < 1 or b > count:
            raise ValueError(f"This PDF has {count} page{'s' if count != 1 else ''}, so {p} is out of range.")
        pages.update(range(a - 1, b))
    if not pages:
        raise ValueError("")
    return sorted(pages)


def page_text(pages):
    """[0, 1, 2, 6] -> "1-3, 7"."""
    out, i = [], 0
    while i < len(pages):
        j = i
        while j + 1 < len(pages) and pages[j + 1] == pages[j] + 1:
            j += 1
        a, b = pages[i] + 1, pages[j] + 1
        out.append(str(a) if a == b else f"{a}-{b}")
        i = j + 1
    return ", ".join(out)


class ExtractDialog(QDialog):
    """After exec(): pages (0-based list), save_to_file (bool), remove (bool)."""

    def __init__(self, parent, count, preset, settings, can_remove=True):
        super().__init__(parent)
        self.setWindowTitle(APP_NAME)
        self.count, self.settings, self.can_remove = count, settings, can_remove
        self.pages = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 14)
        lay.setSpacing(10)
        head = QLabel("Extract pages")
        head.setStyleSheet("font-size: 15px; font-weight: 600;")
        lay.addWidget(head)
        info = QLabel("Copy pages from this PDF into a new PDF. This PDF stays as it is unless you tick "
                      "\"Remove them from this PDF\".")
        info.setWordWrap(True)
        info.setObjectName("subtle")
        lay.addWidget(info)
        form = QFormLayout()
        self.box = QLineEdit(page_text(preset))
        self.box.setPlaceholderText("for example 1-3, 7")
        self.box.setMinimumWidth(260)
        self.box.textChanged.connect(self._check)
        form.addRow(f"Pages (1-{count}):", self.box)
        lay.addLayout(form)
        self.note = QLabel("")
        self.note.setObjectName("subtle")
        lay.addWidget(self.note)
        self.r_open = QRadioButton("Open the new PDF (save it when you're ready)")
        self.r_save = QRadioButton("Save the new PDF now…")
        (self.r_save if settings.value("extract/save", "false") == "true" else self.r_open).setChecked(True)
        lay.addWidget(self.r_open)
        lay.addWidget(self.r_save)
        self.r_remove = QCheckBox("Remove them from this PDF")
        lay.addWidget(self.r_remove)
        buttons = QDialogButtonBox()
        self.ok = buttons.addButton("Extract", QDialogButtonBox.AcceptRole)
        self.ok.setDefault(True)
        buttons.addButton("Cancel", QDialogButtonBox.RejectRole)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self.box.selectAll()
        self._check()

    def _check(self):
        try:
            self.pages = parse_pages(self.box.text(), self.count)
            n = len(self.pages)
            self.note.setText(f"{n} page{'s' if n != 1 else ''}")
        except ValueError as e:
            self.pages = []
            self.note.setText(str(e) or "Type the pages to take out.")
        all_pages = len(self.pages) >= self.count
        self.r_remove.setEnabled(bool(self.pages) and not all_pages and self.can_remove)
        self.r_remove.setToolTip("Click Done first to remove pages from this PDF." if not self.can_remove else
                                 "A PDF needs at least one page, so not all pages can be removed." if all_pages
                                 else "")
        if not self.r_remove.isEnabled():
            self.r_remove.setChecked(False)
        self.ok.setEnabled(bool(self.pages))

    def _accept(self):
        if not self.pages:
            return
        self.save_to_file = self.r_save.isChecked()
        self.remove = self.r_remove.isChecked() and self.r_remove.isEnabled()
        self.settings.setValue("extract/save", "true" if self.save_to_file else "false")
        self.accept()
