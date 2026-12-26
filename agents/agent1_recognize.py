# -*- coding: utf-8 -*-
"""CASE05 Agent 1 事项识别 —— 可直接替换团队仓库 agents/agent1_recognize.py。

严格按团队 contract.md：
  入口：agent1_recognize(ticket)
  输入：ticket = {"ticket_id": str, "raw_text": str}
  输出：
    成功：{"ok": True, "data": {"ticket_id", "事项类型", "置信度", "依据"}, "error": None}
    兜底/失败：{"ok": False, "data": None, "error": {"code": "LOW_CONFIDENCE", "msg": "..."}}
  事项类型只能取：社保转移 / 公积金提取 / 营业执照变更 / 人工咨询（兜底）。
  兜底规则：置信度 < 0.6、候选接近（差 < 0.12）、无命中、事项不在表内。

纯 Python 标准库；不联网；不调用业务系统；不写“已受理”。
本文件自包含，不依赖当前原型包里的其他文件。
"""
import math
import re
import unicodedata

# 与 contract.md 第二节对齐：只允许这 3 类具体事项；人工咨询是兜底，不参与匹配。
ALLOWED_TYPES = ("社保转移", "公积金提取", "营业执照变更")
FALLBACK_NAME = "人工咨询"
THRESHOLD = 0.60
MARGIN = 0.12
TAXONOMY_VERSION = "CASE05-TAX-3-v1.0"

# 每个事项：别名（命中加 alias_weight）、核心词（至少命中 1 个才参与竞争）、
# 关键词权重、惩罚词（防止“公积金贷款”“营业执照注销”等近似表达误分）。
ITEMS = [
    {
        "code": "M-01",
        "name": "社保转移",
        "aliases": ["社保转移", "社保关系转移", "社保跨省转移", "养老保险转移", "医保转移", "转移社保"],
        "require_any": ["社保", "养老", "医保"],
        "alias_weight": 1.6,
        "keywords": [
            ("社保", 0.8), ("社保关系", 1.0), ("转移", 2.0), ("转到", 1.2),
            ("转过去", 1.2), ("转走", 1.0), ("转回", 1.2), ("转出", 1.5),
            ("转入", 1.5), ("跨省", 1.0), ("关系转移", 2.0), ("接续", 1.5),
            ("换城市", 0.8), ("外地", 0.4), ("老家", 0.4), ("养老", 0.6), ("医保", 0.8),
        ],
        "penalties": [],
    },
    {
        "code": "M-02",
        "name": "公积金提取",
        "aliases": ["公积金提取", "提取公积金", "公积金取出来", "公积金提现", "租房提取公积金"],
        "require_any": ["公积金"],
        "alias_weight": 1.6,
        "keywords": [
            ("公积金", 1.0), ("提取", 1.8), ("取出来", 1.0), ("提出来", 1.0),
            ("提现", 1.2), ("租房", 0.8), ("买房", 0.6),
        ],
        "penalties": [("贷款", 2.0), ("缴存", 1.0)],
    },
    {
        "code": "M-03",
        "name": "营业执照变更",
        "aliases": ["营业执照变更", "变更营业执照", "营业执照信息变更", "工商变更", "执照变更"],
        "require_any": ["营业执照", "工商", "公司"],
        "alias_weight": 1.6,
        "keywords": [
            ("营业执照", 1.0), ("变更", 1.5), ("法人", 1.0), ("法定代表人", 1.5),
            ("经营范围", 1.2), ("地址", 0.8), ("名称", 0.6), ("改", 0.5),
            ("工商", 0.8), ("公司", 0.3), ("换", 0.3),
        ],
        "penalties": [],
    },
]

_SCALE = 0.8
_MAX_SCORE = 0.99


def _normalize(text):
    """全角转半角、转小写、去掉空白/标点，只保留文字/数字/下划线。"""
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"[^\w]+", "", text)


def _dedupe(items):
    seen = set()
    out = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _score(raw_score):
    if raw_score <= 0:
        return 0.0
    return min(_MAX_SCORE, round(1.0 - math.exp(-_SCALE * raw_score), 2))


def _match(raw_text):
    """返回按分数降序的候选，以及每个候选的命中词/得分/核心词。"""
    text = _normalize(raw_text)
    candidates = []
    for item in ITEMS:
        core_hit = [w for w in item["require_any"] if w in text]
        if not core_hit:
            # 没有命中核心词：不参与竞争（避免“丢了/补办”等泛词误伤）
            candidates.append(
                {"code": item["code"], "name": item["name"], "score": 0.0,
                 "raw_score": 0.0, "evidence": [], "penalties": [], "core_hit": []}
            )
            continue

        evidence = []
        penalties = []
        seen = set()
        raw_score = 0.0

        for alias in item["aliases"]:
            word = _normalize(alias)
            if word and word not in seen and word in text:
                seen.add(word)
                raw_score += item["alias_weight"]
                evidence.append(alias)

        for word_text, weight in item["keywords"]:
            word = _normalize(word_text)
            if word and word not in seen and word in text:
                seen.add(word)
                raw_score += weight
                evidence.append(word_text)

        for word_text, weight in item["penalties"]:
            word = _normalize(word_text)
            if word and word in text:
                raw_score -= weight
                penalties.append(word_text)

        candidates.append(
            {"code": item["code"], "name": item["name"], "score": _score(raw_score),
             "raw_score": round(raw_score, 3), "evidence": _dedupe(evidence),
             "penalties": _dedupe(penalties), "core_hit": core_hit}
        )

    candidates.sort(key=lambda c: (-c["score"], -c["raw_score"], c["code"]))
    return candidates


def _evidence_text(evidence):
    return "、".join(evidence[:6]) if evidence else "无"


def _fallback(msg):
    """按 contract：兜底/失败 = ok=false, data=null, error={code,msg}。"""
    return {"ok": False, "data": None, "error": {"code": "LOW_CONFIDENCE", "msg": msg}}


def agent1_recognize(ticket):
    """Agent 1 事项识别（团队 contract 版本）。"""
    if not isinstance(ticket, dict):
        return _fallback("输入必须是 {ticket_id, raw_text} 对象")
    ticket_id = ticket.get("ticket_id")
    raw_text = ticket.get("raw_text")
    if not isinstance(ticket_id, str) or not ticket_id.strip():
        return _fallback("缺少 ticket_id，无法识别")
    ticket_id = ticket_id.strip()
    if not isinstance(raw_text, str):
        return _fallback("群众描述不是文本，无法识别")
    raw_text = raw_text.strip()
    if not raw_text:
        return _fallback("群众描述为空，无法识别")
    if len(raw_text) > 1000:
        return _fallback("群众描述过长，请精简后重试，或转人工咨询台")

    candidates = _match(raw_text)
    top = candidates[0] if candidates else None
    second = candidates[1] if len(candidates) > 1 else None
    top_score = top["score"] if top else 0.0
    second_score = second["score"] if second else 0.0

    # 兜底判定：无命中 / 低于阈值 / 候选接近 / 不在 contract 事项表内
    if top is None or top_score <= 0:
        return _fallback("未命中任何事项关键词，识别把握不足，转人工咨询台")
    if top["name"] not in ALLOWED_TYPES:
        return _fallback("识别结果不在现行事项分类表内，转人工咨询台")
    if top_score < THRESHOLD:
        return _fallback(
            "最高候选「%s」%.2f 低于阈值 %.2f，识别把握不足，转人工咨询台"
            % (top["name"], top_score, THRESHOLD)
        )
    if second is not None and second_score > 0 and (top_score - second_score) < MARGIN:
        return _fallback(
            "候选接近「%s」%.2f 与「%s」%.2f（差 %.2f < %.2f），识别把握不足，转人工咨询台"
            % (top["name"], top_score, second["name"], second_score,
               round(top_score - second_score, 2), MARGIN)
        )

    lead = round(top_score - (second_score if second_score > 0 else 0.0), 2)
    lead_text = ("领先次选 %.2f" % lead) if second_score > 0 else "无其他候选"
    basis = (
        "命中关键词/别名：%s；得分 %.2f（阈值 %.2f，%s）；事项编号 %s；分类表版本 %s"
        % (_evidence_text(top["evidence"]), top_score, THRESHOLD, lead_text,
           top["code"], TAXONOMY_VERSION)
    )
    return {
        "ok": True,
        "data": {
            "ticket_id": ticket_id,
            "事项类型": top["name"],
            "置信度": top_score,
            "依据": basis,
        },
        "error": None,
    }


if __name__ == "__main__":
    import json

    demo = {"ticket_id": "T-DEMO", "raw_text": "社保转移，但我只带了身份证"}
    print(json.dumps(agent1_recognize(demo), ensure_ascii=False, indent=2))
