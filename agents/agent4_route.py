# -*- coding: utf-8 -*-
"""CASE05 Agent 4：窗口分流（尤子琳）。

契约：agent4_route(ticket) -> {"ok", "data", "error"}
  ticket = Agent 1 的 data + Agent 2 的 data 合并，至少含
           ticket_id、事项类型、置信度、材料状态。
  data   = {ticket_id, 建议窗口, 是否预约}

权限边界：只读事项标签和材料状态，读取窗口职责表，写分流建议。
治理边界：只输出预审提示，不执行预约，不修改材料状态，不代表已受理。
"""
import json
import os
from collections.abc import Mapping

WIN_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "windows.json")
FALLBACK_ITEM = "人工咨询"
FALLBACK_WINDOW = "大厅 人工咨询台"
LOW_CONFIDENCE = 0.6


def _response(ok, data=None, code="", msg=""):
    return {"ok": ok, "data": data,
            "error": {"code": code, "msg": msg} if not ok else None}


def _load_windows():
    with open(WIN_PATH, encoding="utf-8") as f:
        windows = json.load(f)
    if not isinstance(windows, dict) or FALLBACK_ITEM not in windows:
        raise ValueError("窗口职责表缺少人工咨询兜底项")
    return windows


def _fallback(ticket_id, reason, windows):
    info = windows[FALLBACK_ITEM]
    return _response(True, {
        "ticket_id": ticket_id,
        "建议窗口": info["建议窗口"],
        "是否预约": info["是否预约"],
        "提示": reason,
        "预审声明": "本结果为预审提示，不代表已预约或窗口已作出办理决定；受理决定由窗口人员做出。",
    })


def _has_incomplete_materials(material_status):
    """Return whether Agent 2 marked any material as 无/待核/缺件."""
    incomplete = {"无", "待核", "缺", "缺件"}
    if isinstance(material_status, Mapping):
        return any(str(value).strip() in incomplete for value in material_status.values())
    if isinstance(material_status, list):
        return any(isinstance(item, Mapping)
                   and str(item.get("状态", "")).strip() in incomplete
                   for item in material_status)
    return str(material_status).strip() in incomplete


def agent4_route(ticket):
    """Suggest a service window and appointment status from upstream results."""
    if not isinstance(ticket, Mapping):
        return _response(False, code="INVALID_INPUT", msg="输入必须是对象。")
    ticket_id = ticket.get("ticket_id")
    if not ticket_id:
        return _response(False, code="MISSING_TICKET_ID", msg="缺少 ticket_id。")
    try:
        windows = _load_windows()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return _response(False, code="WINDOW_DIRECTORY_UNAVAILABLE", msg=str(exc))

    item = ticket.get("事项类型")
    confidence = ticket.get("置信度", 1.0)
    if (not isinstance(confidence, (int, float)) or isinstance(confidence, bool)
            or not 0 <= confidence <= 1):
        return _response(False, code="INVALID_CONFIDENCE", msg="置信度须为 0 到 1 的数值。")
    if not isinstance(item, str) or not item.strip():
        return _fallback(ticket_id, "事项类型不明确，请先人工咨询，不硬分窗口。", windows)
    if confidence < LOW_CONFIDENCE or item not in windows:
        return _fallback(ticket_id, "事项识别把握不足或未在窗口职责表中匹配，请人工确认。", windows)

    info = windows[item]
    if not isinstance(info, Mapping) or not info.get("建议窗口"):
        return _fallback(ticket_id, "窗口职责信息未同步，请以现场叫号为准。", windows)
    material_note = ""
    if _has_incomplete_materials(ticket.get("材料状态")):
        material_note = "材料存在缺件或待核项，请先查看一次性告知内容；是否可办理以窗口为准。"
    return _response(True, {
        "ticket_id": ticket_id,
        "建议窗口": info["建议窗口"],
        "是否预约": info["是否预约"],
        "提示": material_note or "如窗口安排调整，以现场叫号为准。",
        "预审声明": "本结果为预审提示，不代表已预约或窗口已作出办理决定；受理决定由窗口人员做出。",
    })
