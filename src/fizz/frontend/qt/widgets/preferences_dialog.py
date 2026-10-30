"""Preferences dialog -- edits the values persisted to ~/.fizz.ini."""

from PyQt5 import QtCore, QtWidgets

from fizz.frontend.qt.widgets.common import load_lucide_icon, polish_controls


class PreferencesDialog(QtWidgets.QDialog):
    def __init__(self, values, dialog_initial_dir, parent=None):
        super().__init__(parent)
        self.setWindowTitle("fizz 设置")
        self.resize(760, 560)
        self.setMinimumSize(680, 480)
        self._dialog_initial_dir = dialog_initial_dir
        self.action = None  # "save" | "open"

        root_layout = QtWidgets.QVBoxLayout(self)
        root_layout.setContentsMargins(24, 20, 24, 20)
        root_layout.setSpacing(12)

        self.exclude_dirs = QtWidgets.QLineEdit(values.get("exclude_dirs", ""))
        self.exclude_files = QtWidgets.QLineEdit(values.get("exclude_files", ""))
        self.vcs_key_file = QtWidgets.QLineEdit(values.get("vcs_key_file", ""))
        self.vcs_options = QtWidgets.QLineEdit(values.get("vcs_options", ""))
        self.obfuscator_path = QtWidgets.QLineEdit(values.get("obfuscator_path", ""))
        self.ftp_url = QtWidgets.QLineEdit(values.get("ftp_url", ""))
        self.ftp_username = QtWidgets.QLineEdit(values.get("ftp_username", ""))
        self.ftp_password = QtWidgets.QLineEdit(values.get("ftp_password", ""))
        self.ftp_password.setEchoMode(QtWidgets.QLineEdit.Password)

        # Section 1: Filter settings
        sec_filter = self._create_group("合并与过滤默认值")
        self._add_row(sec_filter, "排除目录", self.exclude_dirs)
        self._add_row(sec_filter, "排除文件", self.exclude_files)
        root_layout.addWidget(sec_filter)

        # Section 2: Tool paths & options
        sec_tools = self._create_group("加密与加扰工具设置")
        self._add_row(
            sec_tools, "密钥文件", self.vcs_key_file, "浏览...", self._browse_vcs_key
        )
        self._add_row(sec_tools, "保护选项", self.vcs_options)
        self._add_row(
            sec_tools,
            "加扰器路径",
            self.obfuscator_path,
            "浏览...",
            self._browse_obf_tool,
        )
        root_layout.addWidget(sec_tools)

        # Section 3: Delivery & FTP
        sec_ftp = self._create_group("快捷交付与 FTP 默认配置")
        self._add_row(sec_ftp, "FTP 地址", self.ftp_url)
        self._add_row(sec_ftp, "用户名", self.ftp_username)
        self._add_row(sec_ftp, "密码", self.ftp_password)
        root_layout.addWidget(sec_ftp)

        root_layout.addStretch(1)

        # Bottom buttons
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch(1)
        open_btn = QtWidgets.QPushButton("打开配置目录")
        save_btn = QtWidgets.QPushButton("保存配置")
        save_btn.setObjectName("primaryBtn")
        open_btn.clicked.connect(self._on_open)
        save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(open_btn)
        btn_row.addWidget(save_btn)
        root_layout.addLayout(btn_row)

        polish_controls(self)

    def _create_group(self, title):
        group = QtWidgets.QGroupBox(title)
        group.setStyleSheet("""
            QGroupBox {
                font-weight: 600;
                font-size: 13px;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                margin-top: 6px;
                padding-top: 14px;
                background: #FFFFFF;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 6px;
                color: #0F172A;
            }
        """)
        layout = QtWidgets.QGridLayout(group)
        layout.setContentsMargins(16, 8, 16, 10)
        layout.setSpacing(8)
        layout.setColumnMinimumWidth(0, 90)
        layout.setColumnStretch(1, 1)
        return group

    def _add_row(self, group, label_text, field, btn_text=None, btn_cb=None):
        layout = group.layout()
        row = layout.rowCount()
        label = QtWidgets.QLabel(label_text)
        label.setObjectName("FieldLabel")
        label.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        layout.addWidget(label, row, 0)
        layout.addWidget(field, row, 1)
        if btn_text and btn_cb:
            btn = QtWidgets.QPushButton(btn_text)
            btn.setIcon(load_lucide_icon("folder-open"))
            btn.setFixedWidth(85)
            btn.clicked.connect(btn_cb)
            layout.addWidget(btn, row, 2)
        else:
            spacer = QtWidgets.QWidget()
            spacer.setFixedWidth(85)
            layout.addWidget(spacer, row, 2)

    def _browse_vcs_key(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "选择密钥文件",
            self._dialog_initial_dir(self.vcs_key_file.text()),
            "Text files (*.txt);;All (*.*)",
        )
        if path:
            self.vcs_key_file.setText(path)

    def _browse_obf_tool(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "选择 verible-verilog-obfuscate 可执行文件",
            self._dialog_initial_dir(self.obfuscator_path.text()),
            "Executable (*);;All (*.*)",
        )
        if path:
            self.obfuscator_path.setText(path)

    def _on_save(self):
        self.action = "save"
        self.accept()

    def _on_open(self):
        self.action = "open"
        self.accept()

    def values(self):
        return {
            "exclude_dirs": self.exclude_dirs.text().strip(),
            "exclude_files": self.exclude_files.text().strip(),
            "vcs_key_file": self.vcs_key_file.text().strip(),
            "vcs_options": self.vcs_options.text().strip(),
            "obfuscator_path": (
                self.obfuscator_path.text().strip() or "verible-verilog-obfuscate"
            ),
            "ftp_url": self.ftp_url.text().strip(),
            "ftp_username": self.ftp_username.text().strip(),
            "ftp_password": self.ftp_password.text(),
        }
