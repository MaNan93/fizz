"""Shared page chrome, central workspace and resizable output area."""

from PyQt5 import QtCore, QtWidgets


class WorkflowPage(QtWidgets.QWidget):
    def __init__(self, workflow, parent=None):
        super().__init__(parent)
        self.workflow = workflow
        self.setObjectName("WorkflowPage")
        self.root = QtWidgets.QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.root.setSpacing(0)

        # Main splitter (central workspace & outputs)
        self.splitter = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.root.addWidget(self.splitter, 1)

        # Form scroll area
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setObjectName("FormScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        content = QtWidgets.QWidget()
        self.form = QtWidgets.QVBoxLayout(content)
        self.form.setContentsMargins(20, 16, 20, 16)
        self.form.setSpacing(12)
        self.scroll.setWidget(content)
        self.splitter.addWidget(self.scroll)

    def add_output(self, widget):
        self.splitter.addWidget(widget)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        self.splitter.setSizes([380, 260])

    def action_row(self, *buttons):
        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(0, 6, 0, 0)
        row.setSpacing(10)
        row.addStretch(1)
        for widget in buttons:
            row.addWidget(widget)
        self.form.addLayout(row)
