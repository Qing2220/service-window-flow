import unittest
from datetime import date

from agent2_compare import agent2_compare


class Agent2CompareTests(unittest.TestCase):
    def setUp(self):
        self.library = {"示例事项甲": [
            {"version": "v1", "status": "superseded",
             "effective_from": "2024-01-01", "effective_to": "2024-12-31",
             "source": "合成教学数据", "items": ["身份证明"]},
            {"version": "v2", "status": "active",
             "effective_from": "2025-01-01", "effective_to": None,
             "source": "合成教学数据", "items": ["身份证明", "申请表", "证明材料"]},
        ]}

    def test_active_version_compares_each_item(self):
        ticket = {"ticket_id": "CASE05-E01", "事项类型": "示例事项甲",
                  "已提交材料": ["身份证明", {"name": "申请表", "status": "uncertain"}]}
        result = agent2_compare(ticket, self.library, as_of=date(2025, 3, 1))
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["清单版本"], "v2")
        self.assertEqual([x["状态"] for x in result["data"]["材料状态"]],
                         ["有", "待核", "无"])
        self.assertIn("不代表已受理", result["data"]["预审声明"])

    def test_expired_explicit_version_degrades_to_pending(self):
        ticket = {"ticket_id": "CASE05-E02", "事项类型": "示例事项甲",
                  "事项版本": "v1", "已提交材料": ["身份证明"]}
        result = agent2_compare(ticket, self.library, as_of=date(2025, 3, 1))
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["版本状态"], "冲突/无法确认")
        self.assertEqual(result["data"]["提示"], "以窗口现行清单为准")
        self.assertTrue(all(x["状态"] == "待核"
                            for x in result["data"]["材料状态"]))


if __name__ == "__main__":
    unittest.main()
