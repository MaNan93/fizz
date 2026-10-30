"""Obfuscator source, mapping and whitelist controls."""

from fizz import core
from fizz.frontend.qt.views.log_panel import LogPanel
from fizz.frontend.qt.views.workflow_page import WorkflowPage
from fizz.frontend.qt.widgets.common import (
    AdaptiveColumns,
    Section,
    button,
    icon_button,
    line_edit,
)
from fizz.frontend.qt.widgets.theme import VisibleCheckBox


class ObfuscatorPage(WorkflowPage):
    def __init__(self, workflow, controller):
        super().__init__(workflow)
        files = Section("输入与输出文件")
        self.obf_src_edit = line_edit(placeholder="需要混淆加扰的源文件")
        self.obf_out_edit = line_edit(placeholder="加扰后的输出文件")
        files.field(
            "源文件",
            self.obf_src_edit,
            icon_button("folder-open", "选择源文件", controller._browse_obf_src),
            label_width=68,
        )
        files.field(
            "输出文件",
            self.obf_out_edit,
            icon_button("folder-open", "选择输出文件", controller._browse_obf_out),
            label_width=68,
        )
        self.obf_tool_edit = line_edit(core.DEFAULT_OBF_TOOL, readonly=True)
        self.obf_tool_edit.setToolTip("在设置中修改加扰器路径")
        files.field("加扰器", self.obf_tool_edit, label_width=68)
        self.form.addWidget(files)

        maps = Section("Map 文件")
        self.obf_load_map_edit = line_edit(placeholder="可选：已有的映射文件")
        self.obf_save_map_edit = line_edit(placeholder="保存本次映射")
        maps.field(
            "load_map",
            self.obf_load_map_edit,
            icon_button(
                "folder-open", "选择 load_map", controller._browse_obf_load_map
            ),
            label_width=68,
        )
        maps.field(
            "save_map",
            self.obf_save_map_edit,
            icon_button(
                "folder-open", "选择 save_map", controller._browse_obf_save_map
            ),
            label_width=68,
        )

        whitelist = Section("Token 白名单")
        self.obf_whitelist_edit = line_edit()
        whitelist.field(
            "白名单",
            self.obf_whitelist_edit,
            icon_button("folder-open", "选择白名单", controller._browse_obf_whitelist),
            button("编辑", controller._edit_obf_whitelist, "pencil"),
            label_width=68,
        )
        self.obf_first_check = VisibleCheckBox("首次加扰（以白名单作为 load_map）")
        whitelist.body.addWidget(self.obf_first_check)
        self.form.addWidget(AdaptiveColumns(maps, whitelist))

        self.obf_run_btn = button(
            "执行加扰", controller._run_obfuscate, "git-compare", True
        )
        self.action_row(self.obf_run_btn)
        self.form.addStretch(1)

        self.log_panel = LogPanel()
        self.obf_log = self.log_panel.output
        self.add_output(self.log_panel)
