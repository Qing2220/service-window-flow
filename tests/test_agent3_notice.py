# -*- coding: utf-8 -*-
"""Contract-focused tests for CASE05 Agent 3 (standard library only)."""

import unittest
from unittest.mock import patch

from agents import agent3_notice as module


class Agent3NoticeTests(unittest.TestCase):
    def test_multiple_missing_materials_are_reported_once(self):
        result = module.agent3_notice({
            "ticket_id": "T-005",
            "材料状态": {"身份证原件": "有", "原参保地缴费凭证": "无", "转移接续申请表": "无"},
            "清单版本": "CL-SB-2026-03",
        })
        self.assertTrue(result["ok"])
        data = result["data"]
        self.assertEqual(data["缺件清单"], ["原参保地缴费凭证", "转移接续申请表"])
        self.assertEqual(set(data["去哪开"]), set(data["缺件清单"]))
        self.assertEqual(set(data["格式"]), set(data["缺件清单"]))
        self.assertEqual(data["告知草稿"].count("原参保地缴费凭证"), 1)
        self.assertEqual(data["告知草稿"].count("转移接续申请表"), 1)
        self.assertIn("CL-SB-2026-03", data["告知草稿"])
        self.assertIn("不构成受理或办理决定", data["告知草稿"])
        self.assertIn("请向受理窗口确认", data["告知草稿"])

    def test_render_failure_falls_back_to_standard_notice(self):
        with patch.object(module, "_render_notice", side_effect=RuntimeError("test render failure")):
            result = module.agent3_notice({
                "ticket_id": "T-FALLBACK",
                "材料状态": {"转移接续申请表": "无"},
                "清单版本": "CL-SB-2026-03",
            })
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["缺件清单"], ["转移接续申请表"])
        self.assertIn("预审提示", result["data"]["告知草稿"])
        self.assertIn("转移接续申请表", result["data"]["告知草稿"])
        self.assertIn("不构成受理或办理决定", result["data"]["告知草稿"])

    def test_pending_is_not_mislabeled_as_missing(self):
        result = module.agent3_notice({
            "ticket_id": "T-PENDING",
            "材料状态": {"身份证原件": "待核"},
        })
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["缺件清单"], [])
        self.assertIn("仍需人工核实", result["data"]["告知草稿"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
