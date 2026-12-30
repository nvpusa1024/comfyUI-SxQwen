# -*- coding: utf-8 -*-
"""comfyUI-SxQwen —— 为 Qwen-Image-2.1 设计的中文提示词预设插件。

节点：SxQwkuaibo
词条库：presets/ 目录下的 JSON 文件（label=中文短标签，text=中文详细语句）
控件：ComfyUI 原生下拉框（点击弹出可搜索的 Filter list 列表）
前端：web/recall.js —— 打开下拉列表时自动滚动定位到上次选择的词条
"""

from .nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

WEB_DIRECTORY = "./web"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
