# -*- coding: utf-8 -*-
"""CASE 05 编排底座（杨美玲）—— 空框架 + 四个假 agent。

职责：不干具体活，只决定谁先谁后、传给谁、出事了怎么办。
  - 按序调用四个 agent：事项识别 → 清单比对 → 缺件告知 → 窗口分流
  - 生成 ticket_id 并贯穿全线
  - 守治理红线：只出「预审提示」，不代替受理，不出现「已受理」
  - 保证缺件一次性告知，合并成一张提示单
  - 可观测记录写入 data/audit.jsonl

替换真 agent：组员做好后，只改 agents/ 下对应文件，本文件一行不改。
"""
import json
import os
import time

from agents.agent1_recognize import agent1_recognize
from agents.agent2_compare import agent2_compare
from agents.agent3_notice import agent3_notice
from agents.agent4_route import agent4_route

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
AUDIT = os.path.join(DATA, "audit.jsonl")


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


def run(ticket, checklist_lib=None, force_version=None):
    """跑通一条预审流程，返回统一响应格式的「预审提示单」。"""
    if checklist_lib is None:
        checklist_lib = load_json("checklists.json")
    tid = ticket.get("ticket_id") or now_id()
    raw = ticket.get("raw_text", "")
    trace = {"ticket_id": tid, "是否人工改判": False}
    # 兜底/治理：所有文案只允许出现「预审提示」，绝不写「已受理」

    # 1) 事项识别
    r1 = agent1_recognize({"ticket_id": tid, "raw_text": raw})
    if not r1["ok"]:
        trace.update({"事项类型": "人工咨询", "清单版本": None, "缺件判定": "转人工",
                      "建议窗口": "大厅 人工咨询台", "是否人工改判": True})
        log_audit(trace)
        return ok({
            "ticket_id": tid, "性质": "预审提示", "事项类型": "人工咨询",
            "说明": r1["error"]["msg"] + "；本提示不代替受理", "缺件清单": [],
            "建议窗口": "大厅 人工咨询台", "是否预约": False,
            "治理声明": "本结果为预审提示，受理决定由窗口人员做出",
        })
    d1 = r1["data"]
    item = d1["事项类型"]
    trace["事项类型"] = item
    trace["识别依据"] = d1.get("依据", "")

    # 2) 清单版本校验：只用现行版本，拒绝废止清单
    version = force_version or checklist_lib["现行版本"].get(item)
    cl = checklist_lib["清单"].get(version, {})
    if not version or cl.get("是否废止"):
        trace.update({"清单版本": version, "缺件判定": "清单版本异常", "是否人工改判": True})
        log_audit(trace)
        return ok({
            "ticket_id": tid, "性质": "预审提示", "事项类型": item,
            "说明": "清单版本异常或已废止，以窗口现行清单为准；本提示不代替受理",
            "缺件清单": [], "建议窗口": "大厅 人工咨询台", "是否预约": False,
            "治理声明": "本结果为预审提示，受理决定由窗口人员做出",
        })
    trace["清单版本"] = version

    # 3) 清单比对（把 raw_text 作为上下文带上，供假 agent 判断）
    r2 = agent2_compare(dict(d1, raw_text=raw, 清单版本=version), checklist_lib)
    if not r2["ok"]:
        return fail(r2["error"]["code"], r2["error"]["msg"])
    d2 = r2["data"]
    trace["缺件判定"] = {m: s for m, s in d2["材料状态"].items() if s == "无"}

    # 4) 缺件告知：一次说全，合并成一张提示单
    r3 = agent3_notice(d2)
    if not r3["ok"]:
        return fail(r3["error"]["code"], r3["error"]["msg"])
    d3 = r3["data"]

    # 5) 窗口分流
    r4 = agent4_route(dict(d1, **d2))
    if not r4["ok"]:
        return fail(r4["error"]["code"], r4["error"]["msg"])
    d4 = r4["data"]
    trace["建议窗口"] = d4["建议窗口"]
    log_audit(trace)

    return ok({
        "ticket_id": tid,
        "性质": "预审提示",
        "事项类型": item,
        "识别依据": d1.get("依据", ""),
        "清单版本": version,
        "材料状态": d2["材料状态"],
        "缺件清单": d3["缺件清单"],
        "去哪开": d3["去哪开"],
        "格式": d3["格式"],
        "告知草稿": d3["告知草稿"],
        "建议窗口": d4["建议窗口"],
        "是否预约": d4["是否预约"],
        "治理声明": "本结果为预审提示，受理决定由窗口人员做出",
    })


def demo():
    """跑通 5 条样例 + 3 个回归场景，验证编排逻辑。"""
    samples = load_json("samples.json")
    print("=== 5 条样例 ===")
    for s in samples:
        res = run({"ticket_id": s["ticket_id"], "raw_text": s["raw_text"]})
        d = res["data"]
        print(f"{s['ticket_id']} | 事项={d['事项类型']} | 清单={d.get('清单版本')} "
              f"| 缺件={len(d['缺件清单'])}项 | 窗口={d['建议窗口']}")
    print("\n=== 回归场景 ===")
    # 1) 清单过期：强制传废止版本
    r_old = run({"ticket_id": "R-1", "raw_text": "社保转移"}, force_version="CL-SB-2025-01")
    print("清单过期 ->", r_old["data"]["说明"])
    # 2) 缺件一次告知：T-005 只带身份证，应一次列出全部缺件
    r_miss = run({"ticket_id": "R-2", "raw_text": "社保转移，但我只带了身份证"})
    print("缺件一次告知 ->", r_miss["data"]["缺件清单"])
    # 3) 置信低兜底：T-004 含糊
    r_low = run({"ticket_id": "R-3", "raw_text": "那个……办一下"})
    print("置信低兜底 ->", r_low["data"]["事项类型"], "|", r_low["data"]["说明"])
    # 红线检查：输出不得出现「已受理」
    all_text = json.dumps([r_old, r_miss, r_low], ensure_ascii=False)
    print("\n红线检查（不含「已受理」）:", "已受理" not in all_text)
    print("审计记录数:", sum(1 for _ in open(AUDIT, encoding="utf-8")))


if __name__ == "__main__":
    demo()
