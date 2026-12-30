"""CASE05 Agent 2: compare submitted-material declarations to a checklist.

The checklist library is injected as read-only data. No network access,
original-document download, or acceptance decision is performed here.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Mapping, Sequence


def _response(ok: bool, data: dict[str, Any] | None = None,
              code: str = "", msg: str = "") -> dict[str, Any]:
    return {"ok": ok, "data": data if ok else None,
            "error": None if ok else {"code": code, "msg": msg}}


def _parse_date(value: str | date | None) -> date | None:
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(value)


def _active_versions(versions: Sequence[Mapping[str, Any]], on_date: date
                     ) -> list[Mapping[str, Any]]:
    found = []
    for item in versions:
        if item.get("status") != "active":
            continue
        start = _parse_date(item.get("effective_from"))
        end = _parse_date(item.get("effective_to"))
        if start and on_date < start:
            continue
        if end and on_date > end:
            continue
        found.append(item)
    return found


def _pending(ticket_id: str, matter_type: str, version: str | None,
             items: Sequence[str], reason: str) -> dict[str, Any]:
    return _response(True, {
        "ticket_id": ticket_id,
        "材料状态": [{"材料": str(item), "状态": "待核"} for item in items],
        "清单版本": version or "待确认",
        "版本状态": "冲突/无法确认",
        "提示": "以窗口现行清单为准",
        "版本说明": reason,
        "事项类型": matter_type,
        "预审声明": "预审提示，不代表已受理或材料合格",
    })


def agent2_compare(ticket: Mapping[str, Any],
                   checklist_library: Mapping[str, Sequence[Mapping[str, Any]]],
                   *, as_of: date | None = None) -> dict[str, Any]:
    """Compare Agent 1 output/material declarations with a read-only library.

    Required ticket fields: ticket_id, 事项类型, 已提交材料. Optional
    事项版本, when supplied, must equal the unique active version.
    """
    ticket_id, matter_type = ticket.get("ticket_id"), ticket.get("事项类型")
    if not isinstance(ticket_id, str) or not ticket_id.strip() or not matter_type:
        return _response(False, code="INVALID_INPUT",
                         msg="ticket_id 和事项类型为必填项")
    versions = checklist_library.get(str(matter_type))
    if not versions:
        return _response(False, code="CHECKLIST_NOT_FOUND",
                         msg="没有该事项的清单版本记录，转人工核对")
    try:
        active = _active_versions(versions, as_of or date.today())
    except (TypeError, ValueError):
        return _response(False, code="CHECKLIST_INVALID",
                         msg="清单版本日期无效，转人工核对")
    explicit_version = ticket.get("事项版本")
    if len(active) != 1:
        items = [item for v in active for item in v.get("items", [])]
        return _pending(ticket_id, str(matter_type), None, items,
                        "查询日没有且仅有一个有效版本")
    chosen = active[0]
    if explicit_version is not None and explicit_version != chosen.get("version"):
        requested = next((v for v in versions
                          if v.get("version") == explicit_version), None)
        return _pending(ticket_id, str(matter_type), str(explicit_version),
                        requested.get("items", []) if requested else chosen.get("items", []),
                        "工单事项版本与查询日唯一有效版本不一致")

    submitted = ticket.get("已提交材料", [])
    if not isinstance(submitted, list):
        return _response(False, code="INVALID_MATERIALS",
                         msg="已提交材料必须为列表")
    submitted_by_name: dict[str, str] = {}
    for entry in submitted:
        if isinstance(entry, str):
            submitted_by_name[entry.strip()] = "provided"
        elif isinstance(entry, Mapping) and entry.get("name"):
            submitted_by_name[str(entry["name"]).strip()] = str(
                entry.get("status", "provided"))
    state_map = {"provided": "有", "missing": "无", "uncertain": "待核"}
    statuses = []
    for required in chosen.get("items", []):
        name = str(required).strip()
        declared = submitted_by_name.get(name)
        statuses.append({"材料": name,
                         "状态": "无" if declared is None else state_map.get(declared, "待核")})
    return _response(True, {
        "ticket_id": ticket_id,
        "材料状态": statuses,
        "清单版本": chosen["version"],
        "版本状态": "有效",
        "清单来源": chosen.get("source", "未登记"),
        "事项类型": str(matter_type),
        "比对范围": "仅比对材料名称/状态，不读取或下载原件",
        "预审声明": "预审提示，不代表已受理或材料合格",
    })
