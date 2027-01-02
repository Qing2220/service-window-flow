"""CASE05 Agent 2: compare Agent 1 data with the contract checklist library.

The function consumes the repository's native ``checklists.json`` shape and
returns the contract's mapping-form material statuses. It does not read files,
download originals, call business systems, or make an acceptance decision.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Mapping


def _response(ok: bool, data: dict[str, Any] | None = None,
              code: str = "", msg: str = "") -> dict[str, Any]:
    return {"ok": ok, "data": data if ok else None,
            "error": None if ok else {"code": code, "msg": msg}}


def _pending(ticket_id: str, items: list[str], version: str | None,
             reason: str) -> dict[str, Any]:
    return _response(True, {
        "ticket_id": ticket_id,
        "材料状态": {name: "待核" for name in items},
        "清单版本": version,
        "版本状态": "冲突/无法确认",
        "提示": "以窗口现行清单为准",
        "版本说明": reason,
    })


def _submitted_map(value: Any) -> dict[str, str] | None:
    """Return explicit item declarations, or None when the field is absent."""
    if value is None:
        return None
    if not isinstance(value, list):
        raise TypeError("已提交材料必须为列表")
    result: dict[str, str] = {}
    state_map = {"provided": "有", "missing": "无", "uncertain": "待核",
                 "有": "有", "无": "无", "待核": "待核"}
    for entry in value:
        if isinstance(entry, str):
            name, state = entry.strip(), "有"
        elif isinstance(entry, Mapping) and entry.get("name"):
            name = str(entry["name"]).strip()
            state = state_map.get(str(entry.get("status", "provided")), "待核")
        else:
            continue
        if name:
            result[name] = state
    return result


def _infer_statuses(items: list[str], ticket: Mapping[str, Any]
                    ) -> dict[str, str]:
    """Use explicit declarations first; otherwise infer only clear mentions.

    If raw_text says the person brought only a subset, unmentioned checklist
    items are ``无``. For an open-ended or missing description, unmentioned
    items remain ``待核`` rather than being treated as absent.
    """
    declared = _submitted_map(ticket.get("已提交材料"))
    if declared is not None:
        return {name: declared.get(name, "无") for name in items}

    raw_text = ticket.get("raw_text", "")
    if not isinstance(raw_text, str) or not raw_text.strip():
        return {name: "待核" for name in items}

    aliases = {"身份证原件": ("身份证原件", "身份证"),
               "营业执照正副本": ("营业执照正副本", "营业执照"),
               "变更登记申请书": ("变更登记申请书",),
               "提取申请表": ("提取申请表",),
               "转移接续申请表": ("转移接续申请表",),
               "原参保地缴费凭证": ("原参保地缴费凭证",)}
    explicit_states: dict[str, str] = {}
    for name in items:
        terms = aliases.get(name, (name,))
        for term in terms:
            position = raw_text.find(term)
            if position < 0:
                continue
            before = raw_text[max(0, position - 8):position]
            if any(marker in before for marker in
                   ("没有", "未带", "没带", "缺少", "未提供", "未提交")):
                explicit_states[name] = "无"
                break
            if any(marker in before for marker in
                   ("带了", "带着", "携带", "提交了", "已提交", "提供了", "已提供")):
                explicit_states[name] = "有"
                break

    exhaustive = any(marker in raw_text for marker in
                     ("只带", "仅带", "只提供", "仅提供", "只交", "仅交"))
    unknown_state = "无" if exhaustive else "待核"
    return {name: explicit_states.get(name, unknown_state) for name in items}


def agent2_compare(ticket: Mapping[str, Any],
                   checklist_lib: Mapping[str, Any]) -> dict[str, Any]:
    """Compare one Agent 1 result against the native checklist library.

    Contract input: Agent 1's data (``ticket_id``, ``事项类型`` and optional
    ``raw_text``/``已提交材料``) plus the unmodified data/checklists.json
    object (``现行版本`` and ``清单``). Contract output uses a mapping from
    material name to ``有``/``无``/``待核``.
    """
    ticket_id = ticket.get("ticket_id")
    matter_type = ticket.get("事项类型")
    if not isinstance(ticket_id, str) or not ticket_id.strip() or not matter_type:
        return _response(False, code="INVALID_INPUT",
                         msg="ticket_id 和事项类型为必填项")
    if not isinstance(checklist_lib, Mapping):
        return _response(False, code="CHECKLIST_INVALID",
                         msg="清单库结构无效，转人工核对")

    current_versions = checklist_lib.get("现行版本")
    records = checklist_lib.get("清单")
    if not isinstance(current_versions, Mapping) or not isinstance(records, Mapping):
        return _response(False, code="CHECKLIST_INVALID",
                         msg="清单库缺少现行版本或清单记录，转人工核对")

    matter_type = str(matter_type)
    version = current_versions.get(matter_type)
    if not isinstance(version, str) or not version:
        return _response(False, code="CHECKLIST_NOT_FOUND",
                         msg="该事项没有现行清单，转人工核对")
    record = records.get(version)
    if not isinstance(record, Mapping) or record.get("事项类型") != matter_type:
        return _response(False, code="CHECKLIST_INVALID",
                         msg="现行清单记录缺失或事项类型不一致，转人工核对")

    items = record.get("材料")
    if (not isinstance(items, list)
            or not all(isinstance(name, str) and name.strip() for name in items)):
        return _response(False, code="CHECKLIST_INVALID",
                         msg="现行清单材料列表无效，转人工核对")
    items = [name.strip() for name in items]
    if record.get("是否废止") is True:
        return _pending(ticket_id, items, version, "现行版本指向已废止清单")
    if record.get("是否废止") is not False:
        return _response(False, code="CHECKLIST_INVALID",
                         msg="清单废止状态缺失或无效，转人工核对")
    try:
        effective = date.fromisoformat(str(record.get("生效日期", "")))
    except ValueError:
        return _response(False, code="CHECKLIST_INVALID",
                         msg="现行清单生效日期无效，转人工核对")
    if effective > date.today():
        return _pending(ticket_id, items, version, "现行清单尚未生效")

    requested_version = ticket.get("清单版本")
    if requested_version is not None and requested_version != version:
        return _pending(ticket_id, items, version,
                        "输入版本不是清单库标记的现行版本")

    try:
        statuses = _infer_statuses(items, ticket)
    except TypeError as exc:
        return _response(False, code="INVALID_MATERIALS", msg=str(exc))
    return _response(True, {
        "ticket_id": ticket_id,
        "材料状态": statuses,
        "清单版本": version,
        "版本状态": "有效",
    })
