# -*- coding: utf-8 -*-
"""Agent 2 清单比对 —— 假 agent（韦笑后续替换此文件）。

契约：agent2_compare(ticket, checklist_lib) -> {"ok", "data", "error"}
  ticket = Agent 1 的 data（含 ticket_id, 事项类型）+ 清单版本库
  data   = {ticket_id, 材料状态: {材料名: 有/无/待核}, 清单版本}
"""
import json
import os

LIB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "checklists.json")


def agent2_compare(ticket, checklist_lib=None):
    """假实现：按现行清单逐项标「有/无」，用关键词猜带没带。真实现请整体替换。"""
    if checklist_lib is None:
        with open(LIB_PATH, encoding="utf-8") as f:
            checklist_lib = json.load(f)
    tid = ticket["ticket_id"]
    item = ticket["事项类型"]
    version = checklist_lib["现行版本"].get(item)
    cl = checklist_lib["清单"].get(version, {})
    # 假规则：原文提到「身份证」就算带了身份证，其余标「无」
    raw = ticket.get("raw_text", "")
    status = {}
    for m in cl.get("材料", []):
        status[m] = "有" if (m in raw or (m == "身份证原件" and "身份证" in raw)) else "无"
    return {
        "ok": True,
        "data": {"ticket_id": tid, "材料状态": status, "清单版本": version},
        "error": None,
    }
