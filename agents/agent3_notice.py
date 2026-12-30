# -*- coding: utf-8 -*-
"""Agent 3 缺件告知：将 Agent 2 状态合并成一张预审提示草稿。

按 contract.md 接受 ticket = {ticket_id, 材料状态: {材料名: 有/无/待核}, 清单版本}，
返回缺件清单、去哪开、格式三个以材料名为键的字典及告知草稿。
不猜测未提供的办事地点/格式，不发送消息，也不代替窗口受理。
"""


def _response(ok, data=None, code=None, msg=None):
    return {
        "ok": ok,
        "data": data if ok else None,
        "error": None if ok else {"code": code, "msg": msg},
    }


def _render_notice(missing, where, formats, version):
    """Render one notice. Kept separate so fallback behavior is testable."""
    lines = ["办事材料预审提示"]
    if version:
        lines.append(f"核对清单版本：{version}")
    if missing:
        lines.append("请一次性补齐以下材料：")
        for name in missing:
            lines.append(f"- {name}：去哪开/办理地点：{where[name]}；格式要求：{formats[name]}。")
    else:
        lines.append("当前清单中没有标记为缺少的材料。")
    lines.append("本提示仅供办事前预审参考，不构成受理或办理决定；请以窗口工作人员核验结果为准。")
    return "\n".join(lines)


def agent3_notice(ticket):
    """Create a single plain-language notice from Agent 2's checklist result."""
    if not isinstance(ticket, dict):
        return _response(False, code="INVALID_TICKET", msg="输入必须是对象")

    ticket_id = ticket.get("ticket_id")
    if not isinstance(ticket_id, str) or not ticket_id.strip():
        return _response(False, code="MISSING_TICKET_ID", msg="缺少有效 ticket_id")
    status = ticket.get("材料状态")
    if not isinstance(status, dict):
        return _response(False, code="INVALID_MATERIAL_STATUS", msg="材料状态必须是材料名到状态的对象")
    if any(not isinstance(name, str) or not name.strip() for name in status):
        return _response(False, code="INVALID_MATERIAL_NAME", msg="材料名称必须为非空文本")
    invalid = [name for name, value in status.items()
               if not isinstance(value, str) or value not in {"有", "无", "待核"}]
    if invalid:
        return _response(False, code="INVALID_MATERIAL_STATUS", msg="材料状态只能为有、无或待核")

    missing = [name for name, value in status.items() if value == "无"]
    pending = [name for name, value in status.items() if value == "待核"]
    # Agent 2's contract does not supply issuing offices or document formats.
    # Explicitly ask for confirmation instead of fabricating government rules.
    where = {name: "清单未注明，请向相关出具单位或受理窗口确认" for name in missing}
    formats = {name: "清单未注明，请向受理窗口确认纸质/电子及份数要求" for name in missing}
    version = ticket.get("清单版本")
    if version is not None and not isinstance(version, str):
        version = str(version)
    version = version or ""

    try:
        draft = _render_notice(missing, where, formats, version)
    except Exception:
        # Required fallback: a failed prose render must not leave the resident
        # without a usable consolidated list. Keep the same safety boundary.
        draft = "办事材料预审提示\n请一次性补齐以下材料：" + (
            "\n" + "\n".join(f"- {name}（地点和格式请向受理窗口确认）" for name in missing)
            if missing else "\n当前清单中没有标记为缺少的材料。"
        ) + "\n本提示不构成受理或办理决定；请以窗口工作人员核验结果为准。"

    if pending:
        draft += "\n以下材料仍需人工核实，暂不作为缺件或齐备处理：" + "、".join(pending) + "。"

    data = {
        "ticket_id": ticket_id,
        "缺件清单": missing,
        "去哪开": where,
        "格式": formats,
        "告知草稿": draft,
    }
    return _response(True, data=data)
