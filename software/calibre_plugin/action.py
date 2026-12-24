"""The toolbar button and the small window that asks for the address and code."""
import os

from calibre.gui2 import Dispatcher, error_dialog, info_dialog
from calibre.gui2.actions import InterfaceAction
from calibre.gui2.threaded_jobs import ThreadedJob
from calibre.ptempfile import TemporaryDirectory
from calibre.utils.config import JSONConfig
from calibre_plugins.ereader.sender import choose, convert, send
from qt.core import QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit

prefs = JSONConfig("plugins/ereader")
prefs.defaults["address"] = "http://ereader.local:8080"


class Ask(QDialog):
    def __init__(self, parent, count):
        QDialog.__init__(self, parent)
        self.setWindowTitle("Send to E-Reader")
        form = QFormLayout(self)
        form.addRow(QLabel(f"{count} book{'s' if count != 1 else ''}. On the reader, open the menu and choose Send books."))
        self.address, self.code = QLineEdit(prefs["address"]), QLineEdit()
        form.addRow("Address", self.address)
        form.addRow("Code", self.code)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self.code.setFocus()


def work(db, ids, address, code, log=None, abort=None, notifications=None):
    """runs in the background; returns (sent titles, problems)"""
    sent, problems = [], []
    with TemporaryDirectory("_ereader") as tmp:
        for i, n in enumerate(ids):
            if abort is not None and abort.is_set():
                break
            mi = db.get_metadata(n)
            try:
                fmt, other = choose(db.formats(n))
                if not fmt:
                    raise ValueError("no format that the reader can show")
                path = os.path.join(tmp, f"{n}.{fmt.lower()}")
                db.copy_format_to(n, fmt, path)
                if other:
                    convert(path, os.path.join(tmp, f"{n}-out.epub"))
                    path, fmt = os.path.join(tmp, f"{n}-out.epub"), "EPUB"

                def step(part, i=i, title=mi.title):
                    if notifications is not None:
                        notifications.put(((i + part) / len(ids), title))
                send(address, code, path, {"title": mi.title, "author": " & ".join(a for a in mi.authors or () if a != "Unknown"), "uuid": mi.uuid, "format": fmt.lower()},
                     db.cover(n) or b"", step)
                sent.append(mi.title)
            except Exception as e:
                problems.append(f"{mi.title}: {e}")
                if log is not None:
                    log.exception(mi.title)
    return sent, problems


class SendAction(InterfaceAction):
    name = "Send to E-Reader"
    action_spec = ("Send to E-Reader", None, "Send the selected books to the e-reader", None)
    action_type = "current"

    def genesis(self):
        self.qaction.setIcon(get_icons("icon.png", "Send to E-Reader"))        # noqa: F821  (given by Calibre)
        self.qaction.triggered.connect(self.begin)

    def begin(self):
        ids = [self.gui.library_view.model().id(r) for r in self.gui.library_view.selectionModel().selectedRows()]
        if not ids:
            return error_dialog(self.gui, "Send to E-Reader", "Select one or more books first.", show=True)
        ask = Ask(self.gui, len(ids))
        if ask.exec() != QDialog.DialogCode.Accepted:
            return
        prefs["address"] = ask.address.text().strip()
        job = ThreadedJob("ereader", f"Send {len(ids)} to E-Reader", work, (self.gui.current_db.new_api, ids, prefs["address"], ask.code.text()), {},
                          Dispatcher(self.finished), max_concurrent_count=1)
        self.gui.job_manager.run_threaded_job(job)
        self.gui.status_bar.show_message("Sending to E-Reader", 3000)

    def finished(self, job):
        if job.failed:
            return self.gui.job_exception(job, dialog_title="Send to E-Reader")
        sent, problems = job.result
        if problems:
            return error_dialog(self.gui, "Send to E-Reader", f"{len(sent)} sent, {len(problems)} not sent.", det_msg="\n".join(problems), show=True)
        info_dialog(self.gui, "Send to E-Reader", f"{len(sent)} sent.", show=True, show_copy_button=False)
