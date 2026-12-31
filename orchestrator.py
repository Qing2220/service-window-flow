# -*- coding: utf-8 -*-
"""CASE 05 编排底座（杨美玲）—— 已适配三名组员的真 agent。

职责：不干具体活，只决定谁先谁后、传给谁、出事了怎么办。
  - 按序调用四个 agent：事项识别 → 清单比对 → 缺件告知 → 窗口分流
  - 生成 ticket_id 并贯穿全线
  - 守治理红线：只出「预审提示」，不代替受理，不出现「已受理」
  - 保证缺件一次性告知，合并成一张提示单
  - 可观测记录写入 data/audit.jsonl

【底座适配层说明】组员真 agent 与最初 contract 有三处接口差异，由底座吸收，
组员代码一行不用改：
  1. A2（韦笑）期望 checklist_library 为「{事项类型: [版本列表]}」结构，
     而底座 data/checklists.json 是「{现行版本, 清单}」结构 → build_checklist_library() 转换。
  2. A2 要求 ticket 含「已提交材料」列表 → 底座从原文推断或由调用方传入。
  3. A2 输出「材料状态」是列表 [{材料,状态}]，A3 要求是字典 {材料:状态}
     → to_status_dict() 转换。

A4（尤子琳）尚未交付，暂沿用假 agent；等真实现覆盖 agents/agent4_route.py 即可，
签名不变，本框架仍不用改。
"""
import json
import os
import time

from agents.agent1_recognize import agent1_recognize
from agents.agent2.agent2_compare import agent2_compare
from agents.agent3_notice import agent3_notice
from agents.agent4_route import agent4_route

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
AUDIT = os.path.join(DATA, "audit.jsonl")
GOVERNANCE = "本结果为预审提示，受理决定由窗口人员做出"


def load_json(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def now_id():
    return "T-" + time.strftime("%H%M%S")


def ok(data):
    return {"ok": True, "data": data, "error": None}


def fail(code, msg):
    return {"ok": False, "data": None, "error": {"code": code, "msg": msg}}


def log_audit(rec):
    """可观测性：追加一条记录，含依据/清单版本/缺件判定/是否人工改判/窗口/时间。"""
    rec["时间戳"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(AUDIT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ---- 适配层 1：底座清单库 -> A2 期望的版本库结构 ----
def build_checklist_library(lib):
    """{现行版本, 清单} -> {事项类型: [{version,status,effective_from,effective_to,source,items}]}"""
    out = {}
    for version, cl in lib["清单"].items():
        item = {
            "version": version,
            "status": "superseded" if cl.get("是否废止") else "active",
            "effective_from": cl.get("生效日期"),
            "effective_to": None,
            "source": "底座清单库（合成教学数据）",
            "items": cl.get("材料", []),
        }
        out.setdefault(cl["事项类型"], []).append(item)
    return out


# ---- 适配层 2：从原文推断申报材料（假数据阶段；调用方可显式传 已提交材料 覆盖） ----
MATERIAL_ALIASES = {
    "身份证原件": ["身份证"],
    "原参保地缴费凭证": ["缴费凭证", "参保凭证"],
    "转移接续申请表": ["转移接续申请表", "申请表"],
    "租房合同": ["租房合同", "租赁合同"],
    "提取申请表": ["提取申请表"],
    "营业执照正副本": ["营业执照"],
    "变更登记申请书": ["变更登记申请书"],
    "住所使用证明": ["住所使用证明"],
}


def infer_submitted(raw_text, materials):
    """按关键词从群众描述推断已提交材料；未提供则空列表（按全部缺件一次性告知）。"""
    return [m for m, aliases in MATERIAL_ALIASES.items()
            if m in materials and any(a in raw_text for a in aliases)]


# ---- 适配层 3：A2 列表式材料状态 -> A3 字典式材料状态 ----
def to_status_dict(status_list):
    return {x["材料"]: x["状态"] for x in status_list}


def run(ticket, checklist_lib=None, force_version=None, submitted=None):
    """跑通一条预审流程，返回统一响应格式的「预审提示单」。"""
    if checklist_lib is None:
        checklist_lib = load_json("checklists.json")
    tid = ticket.get("ticket_id") or now_id()
    raw = ticket.get("raw_text", "")
    trace = {"ticket_id": tid, "是否人工改判": False}

    # 1) 事项识别（余文婷 真实现，完全按契约）
    r1 = agent1_recognize({"ticket_id": tid, "raw_text": raw})
    if not r1["ok"]:
        trace.update({"事项类型": "人工咨询", "清单版本": None, "缺件判定": "转人工",
                      "建议窗口": "大厅 人工咨询台", "是否人工改判": True})
        log_audit(trace)
        return ok({
            "ticket_id": tid, "性质": "预审提示", "事项类型": "人工咨询",
            "说明": r1["error"]["msg"] + "；本提示不代替受理", "缺件清单": [],
            "建议窗口": "大厅 人工咨询台", "是否预约": False,
            "治理声明": GOVERNANCE,
        })
    d1 = r1["data"]
    item = d1["事项类型"]
    trace["事项类型"] = item
    trace["识别依据"] = d1.get("依据", "")

    # 2) 清单比对（韦笑 真实现）：经适配层传版本库与已提交材料
    library = build_checklist_library(checklist_lib)
    materials = checklist_lib["清单"].get(
        checklist_lib["现行版本"].get(item), {}).get("材料", [])
    a2_ticket = {
        "ticket_id": tid,
        "事项类型": item,
        "已提交材料": submitted if submitted is not None else infer_submitted(raw, materials),
    }
    if force_version:
        a2_ticket["事项版本"] = force_version  # 回归：触发 A2 版本冲突降级
    r2 = agent2_compare(a2_ticket, library)
    if not r2["ok"]:
        return fail(r2["error"]["code"], r2["error"]["msg"])
    d2 = r2["data"]
    status_dict = to_status_dict(d2["材料状态"])
    trace["清单版本"] = d2.get("清单版本")
    trace["版本状态"] = d2.get("版本状态")
    trace["缺件判定"] = {m: s for m, s in status_dict.items() if s == "无"}

    # 3) 缺件告知（王文静 真实现）：把列表转字典后传入
    r3 = agent3_notice({
        "ticket_id": tid,
        "材料状态": status_dict,
        "清单版本": d2.get("清单版本"),
    })
    if not r3["ok"]:
        return fail(r3["error"]["code"], r3["error"]["msg"])
    d3 = r3["data"]

    # 4) 窗口分流（尤子琳 假 agent，待替换）
    r4 = agent4_route(dict(d1, **{"材料状态": status_dict}))
    if not r4["ok"]:
        return fail(r4["error"]["code"], r4["error"]["msg"])
    d4 = r4["data"]
    trace["建议窗口"] = d4["建议窗口"]
    log_audit(trace)

    result = {
        "ticket_id": tid,
        "性质": "预审提示",
        "事项类型": item,
        "识别依据": d1.get("依据", ""),
        "清单版本": d2.get("清单版本"),
        "版本状态": d2.get("版本状态"),
        "材料状态": status_dict,
        "缺件清单": d3["缺件清单"],
        "去哪开": d3["去哪开"],
        "格式": d3["格式"],
        "告知草稿": d3["告知草稿"],
        "建议窗口": d4["建议窗口"],
        "是否预约": d4["是否预约"],
        "治理声明": GOVERNANCE,
    }
    if d2.get("提示"):
        result["版本提示"] = d2["提示"]
    return ok(result)


def demo():
    """跑通 5 条样例 + 3 个回归场景，验证编排逻辑。"""
    samples = load_json("samples.json")
    print("=== 5 条样例 ===")
    for s in samples:
        res = run({"ticket_id": s["ticket_id"], "raw_text": s["raw_text"]})
        d = res["data"]
        print(f"{s['ticket_id']} | 事项={d['事项类型']} | 清单={d.get('清单版本')} "
              f"| 版本状态={d.get('版本状态')} | 缺件={len(d['缺件清单'])}项 "
              f"| 窗口={d['建议窗口']}")
    print("\n=== 回归场景 ===")
    r_old = run({"ticket_id": "R-1", "raw_text": "社保转移"}, force_version="CL-SB-2025-01")
    print("清单过期 -> 版本状态=", r_old["data"].get("版本状态"),
          "| 提示=", r_old["data"].get("版本提示"))
    r_miss = run({"ticket_id": "R-2", "raw_text": "社保转移，但我只带了身份证"})
    print("缺件一次告知 ->", r_miss["data"]["缺件清单"])
    r_low = run({"ticket_id": "R-3", "raw_text": "那个……办一下"})
    print("置信低兜底 ->", r_low["data"]["事项类型"], "|", r_low["data"]["说明"])
    all_text = json.dumps([r_old, r_miss, r_low], ensure_ascii=False)
    print("\n红线检查（不含「已受理」）:", "已受理" not in all_text)
    print("审计记录数:", sum(1 for _ in open(AUDIT, encoding="utf-8")))


if __name__ == "__main__":
    demo()
