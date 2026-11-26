"""FTP directory browser dialog, used by the RLskit tab to pick an upload
target directory without typing a path by hand."""

from PyQt5 import QtCore, QtWidgets

from fizz import core
from fizz.frontend.qt.workers import FtpConnectWorker, FtpListWorker
from fizz.frontend.qt.widgets.common import load_lucide_icon, polish_controls


class FtpBrowserDialog(QtWidgets.QDialog):
    def __init__(self, url, user, passwd, parent=None):
        super().__init__(parent)
        self.host, self.current_path = core.parse_ftp_target(url)
        self.user = user
        self.passwd = passwd
        self.ftp = None
        self.selected_url = None
        self._worker = None

        self.setWindowTitle(f"浏览 FTP — {self.host}")
        self.resize(520, 400)

        nav_row = QtWidgets.QHBoxLayout()
        self.up_btn = QtWidgets.QPushButton("↑ 上级")
        self.up_btn.setEnabled(False)
        self.up_btn.clicked.connect(self._go_up)
        self.refresh_btn = QtWidgets.QPushButton("刷新")
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.clicked.connect(self._refresh)
        self.path_edit = QtWidgets.QLineEdit(self.current_path)
        self.path_edit.setReadOnly(True)
        nav_row.addWidget(self.up_btn)
        nav_row.addWidget(self.refresh_btn)
        nav_row.addWidget(self.path_edit, 1)

        self.listbox = QtWidgets.QListWidget()
        self.listbox.itemDoubleClicked.connect(self._go_into)

        self.status_label = QtWidgets.QLabel("正在连接...")

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch(1)
        cancel_btn = QtWidgets.QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        self.ok_btn = QtWidgets.QPushButton("选择此目录")
        self.ok_btn.setObjectName("primaryBtn")
        self.ok_btn.setEnabled(False)
        self.ok_btn.clicked.connect(self._select)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.ok_btn)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(nav_row)
        layout.addWidget(self.listbox, 1)
        layout.addWidget(self.status_label)
        layout.addLayout(btn_row)
        polish_controls(self)

        QtCore.QTimer.singleShot(0, self._connect)

    def _connect(self):
        self._worker = FtpConnectWorker(self.host, self.user, self.passwd, self.current_path, self)
        self._worker.listed.connect(self._on_connected)
        self._worker.failed.connect(lambda msg: self.status_label.setText(f"连接失败: {msg}"))
        self._worker.start()

    def _on_connected(self, pwd, entries):
        self.ftp = self._worker.ftp
        self._show_listing(pwd, entries)

    def _list(self, path):
        self.status_label.setText("加载中...")
        self._worker = FtpListWorker(self.ftp, path, self)
        self._worker.listed.connect(self._show_listing)
        self._worker.failed.connect(lambda msg: self.status_label.setText(f"错误: {msg}"))
        self._worker.start()

    @staticmethod
    def _format_size(size):
        if size < 1024:
            return f"{size} B"
        if size < 1048576:
            return f"{size / 1024:.1f} KB"
        if size < 1073741824:
            return f"{size / 1048576:.1f} MB"
        return f"{size / 1073741824:.2f} GB"

    def _refresh(self):
        if self.ftp is not None:
            self._list(self.current_path)

    def _show_listing(self, pwd, entries):
        self.current_path = pwd
        self.path_edit.setText(pwd)
        self.listbox.clear()
        dir_count = 0
        file_count = 0
        for entry in entries:
            if isinstance(entry, str):
                entry = {"name": entry, "is_dir": True, "size": 0, "mtime": ""}
            name = entry["name"]
            is_dir = entry.get("is_dir", False)
            if is_dir:
                dir_count += 1
                item = QtWidgets.QListWidgetItem(load_lucide_icon("folder"), name)
            else:
                file_count += 1
                size_str = self._format_size(entry.get("size", 0))
                mtime = entry.get("mtime", "")
                meta = f"{size_str}  {mtime}".strip()
                icon = "archive" if name.endswith((".tar.gz", ".tgz", ".zip")) else "file-text"
                item = QtWidgets.QListWidgetItem(
                    load_lucide_icon(icon), f"{name}    ({meta})"
                )
            item.setData(QtCore.Qt.UserRole, entry)
            self.listbox.addItem(item)
        self.up_btn.setEnabled(pwd != "/")
        self.refresh_btn.setEnabled(True)
        self.ok_btn.setEnabled(True)
        self.status_label.setText(f"{pwd}  ({dir_count} 个目录, {file_count} 个文件)")

    def _go_into(self, item):
        entry = item.data(QtCore.Qt.UserRole)
        if isinstance(entry, dict):
            if not entry.get("is_dir", False):
                self.status_label.setText(
                    f"文件: {entry['name']}  ({self._format_size(entry.get('size', 0))}, {entry.get('mtime', '')})"
                )
                return
            name = entry["name"]
        else:
            name = entry or item.text()
        new_path = self.current_path.rstrip("/") + "/" + name
        self._list(new_path)

    def _go_up(self):
        if self.current_path == "/":
            return
        parent = "/".join(self.current_path.rstrip("/").split("/")[:-1]) or "/"
        self._list(parent)

    def _select(self):
        path = self.current_path.rstrip("/") + "/"
        self.selected_url = f"ftp://{self.host}{path}"
        self.accept()

    def _cleanup_connection(self):
        if self._worker is not None and self._worker.isRunning():
            self._worker.wait(2000)
        if self.ftp is not None:
            try:
                self.ftp.quit()
            except Exception:
                pass
            self.ftp = None

    def closeEvent(self, event):
        self._cleanup_connection()
        super().closeEvent(event)

    def reject(self):
        self._cleanup_connection()
        super().reject()
