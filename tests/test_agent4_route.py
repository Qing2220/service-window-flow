# -*- coding: utf-8 -*-
"""Contract-focused tests for CASE05 Agent 4."""
import unittest
from agents.agent4_route import agent4_route


class Agent4RouteTests(unittest.TestCase):
    def test_complete_social_security_case_uses_window_directory(self):
        result = agent4_route({"ticket_id": "T-A4-001", "事项类型": "社保转移",
                               "置信度": 0.95, "材料状态": {"身份证原件": "有"}})
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["建议窗口"], "A 区 社保综合窗口")
        self.assertTrue(result["data"]["是否预约"])
        self.assertIn("预审提示", result["data"]["预审声明"])
        self.assertNotIn("已受理", result["data"]["预审声明"])

    def test_low_confidence_falls_back_to_manual_consultation(self):
        result = agent4_route({"ticket_id": "T-A4-002", "事项类型": "社保转移",
                               "置信度": 0.4, "材料状态": {}})
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["建议窗口"], "大厅 人工咨询台")
        self.assertFalse(result["data"]["是否预约"])

    def test_unknown_window_falls_back_and_warns(self):
        result = agent4_route({"ticket_id": "T-A4-003", "事项类型": "未知事项",
                               "置信度": 0.95, "材料状态": {}})
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["建议窗口"], "大厅 人工咨询台")
        self.assertIn("人工确认", result["data"]["提示"])

    def test_missing_material_keeps_routing_suggestion_and_warns(self):
        result = agent4_route({"ticket_id": "T-A4-004", "事项类型": "公积金提取",
                               "置信度": 0.9, "材料状态": {"租房合同": "无"}})
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["建议窗口"], "B 区 公积金专窗")
        self.assertIn("缺件", result["data"]["提示"])

    def test_invalid_input_is_rejected(self):
        result = agent4_route({"事项类型": "社保转移"})
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "MISSING_TICKET_ID")


if __name__ == "__main__":
    unittest.main(verbosity=2)
