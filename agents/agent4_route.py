# -*- coding: utf-8 -*-
"""Agent 4 窗口分流 —— 假 agent（尤子琳后续替换此文件）。

契约：agent4_route(ticket) -> {"ok", "data", "error"}
  ticket = Agent 1 + Agent 2 的 data 合并（含 ticket_id, 事项类型, 材料状态）
  data   = {ticket_id, 建议窗口, 是否预约}
"""
import json
import os

WIN_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "windows.json")


def agent4_route(ticket):
    """假实现：按事项类型查窗口职责表，缺件时提示先补齐。真实现请整体替换。"""
    with open(WIN_PATH, encoding="utf-8") as f:
        win = json.load(f)
    tid = ticket["ticket_id"]
    item = ticket.get("事项类型", "人工咨询")
    info = win.get(item, win["人工咨询"])
    return {
        "ok": True,
        "data": {"ticket_id": tid, "建议窗口": info["建议窗口"], "是否预约": info["是否预约"]},
        "error": None,
    }
