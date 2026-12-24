# -*- coding: utf-8 -*-
"""Agent 3 缺件告知 —— 假 agent（王文静后续替换此文件）。

契约：agent3_notice(ticket) -> {"ok", "data", "error"}
  ticket = Agent 2 的 data（含 ticket_id, 材料状态, 清单版本）
  data   = {ticket_id, 缺件清单, 去哪开, 格式, 告知草稿}
"""
PLACE = {
    "身份证原件": "本人户籍所在地派出所或政务大厅自助机",
    "原参保地缴费凭证": "原参保地社保经办机构",
    "转移接续申请表": "大厅 A 区领表台或网上办事大厅下载",
    "租房合同": "房东或房屋租赁备案窗口",
    "提取申请表": "大厅 B 区领表台",
    "营业执照正副本": "原登记机关",
    "变更登记申请书": "大厅 C 区领表台",
    "住所使用证明": "产权方或物业开具",
}


def agent3_notice(ticket):
    """假实现：把所有「无」的材料合并成一张告知单，一次说全。真实现请整体替换。"""
    tid = ticket["ticket_id"]
    status = ticket.get("材料状态", {})
    missing = [m for m, s in status.items() if s == "无"]
    where = {m: PLACE.get(m, "相关业务部门") for m in missing}
    fmt = {m: "原件 1 份" if "原件" in m or "正副本" in m else "纸质 1 份" for m in missing}
    if missing:
        lines = ["您这次还缺以下材料，请一次性备齐：" ]
        for i, m in enumerate(missing, 1):
            lines.append(f"{i}. {m}（到 {where[m]} 办理，需 {fmt[m]}）")
        draft = "\n".join(lines)
    else:
        draft = "材料齐全，可直接到对应窗口办理。"
    return {
        "ok": True,
        "data": {"ticket_id": tid, "缺件清单": missing, "去哪开": where,
                 "格式": fmt, "告知草稿": draft},
        "error": None,
    }
