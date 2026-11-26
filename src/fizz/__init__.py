"""
fizz - SystemVerilog 工具箱
提供 VCS Protect 加密、RLskit 快捷交付打包上传与后仿分析等功能。

The Qt frontend (`fizz.frontend.qt.main:main`) is the packaged `fizz`
console script; importing it here would pull in PyQt5 just to import this
package, so it's left as a submodule import (`from fizz.frontend.qt.main
import main`) rather than re-exported at the top level.
"""

__version__ = "0.0.1"
