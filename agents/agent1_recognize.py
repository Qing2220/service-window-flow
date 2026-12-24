# -*- coding: utf-8 -*-
"""Agent 1 事项识别 —— 假 agent（余文婷后续替换此文件）。

契约：agent1_recognize(ticket) -> {"ok", "data", "error"}
  ticket = {ticket_id, raw_text}
  data   = {ticket_id, 事项类型, 置信度, 依据}
"""
KEYWORDS = {
    "社保转移": ["社保", "转移", "参保"],
    "公积金提取": ["公积金", "提取"],
    "营业执照变更": ["营业执照", "变更", "公司地址"],
}


def agent1_recognize(ticket):
    """假实现：简单关键词打分，验证编排流程用。真实现请整体替换本函数。"""
    tid = ticket["ticket_id"]
    text = ticket.get("raw_text", "")
    best, score, hit = "人工咨询", 0.0, ""
    for item, words in KEYWORDS.items():
        matched = [w for w in words if w in text]
        if matched:
            s = min(0.95, 0.5 + 0.15 * len(matched))
            if s > score:
                best, score, hit = item, s, "关键词：" + "/".join(matched)
    if score < 0.6:
        return {
            "ok": False,
            "data": None,
            "error": {"code": "LOW_CONFIDENCE", "msg": "识别把握不足，转人工咨询台"},
        }
    return {
        "ok": True,
        "data": {"ticket_id": tid, "事项类型": best, "置信度": score, "依据": hit},
        "error": None,
    }
