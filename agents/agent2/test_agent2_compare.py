import unittest

from agent2_compare import agent2_compare


class Agent2CompareTests(unittest.TestCase):
    def setUp(self):
        self.checklist_lib = {
            "现行版本": {"社保转移": "CL-SB-2026-03"},
            "清单": {
                "CL-SB-2026-03": {
                    "事项类型": "社保转移",
                    "生效日期": "2026-01-01",
                    "是否废止": False,
                    "材料": ["身份证原件", "原参保地缴费凭证", "转移接续申请表"],
                },
                "CL-SB-2025-01": {
                    "事项类型": "社保转移",
                    "生效日期": "2025-01-01",
                    "是否废止": True,
                    "材料": ["身份证原件", "老版转移单"],
                },
            },
        }

    def test_native_contract_returns_mapping_statuses(self):
        ticket = {
            "ticket_id": "T-005",
            "事项类型": "社保转移",
            "依据": "关键词：社保转移",
            "raw_text": "社保转移，但我只带了身份证",
        }
        result = agent2_compare(ticket, self.checklist_lib)
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["清单版本"], "CL-SB-2026-03")
        self.assertEqual(result["data"]["材料状态"], {
            "身份证原件": "有",
            "原参保地缴费凭证": "无",
            "转移接续申请表": "无",
        })

    def test_retired_version_request_degrades_to_pending(self):
        ticket = {
            "ticket_id": "T-OLD",
            "事项类型": "社保转移",
            "清单版本": "CL-SB-2025-01",
            "已提交材料": ["身份证原件"],
        }
        result = agent2_compare(ticket, self.checklist_lib)
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["版本状态"], "冲突/无法确认")
        self.assertEqual(result["data"]["提示"], "以窗口现行清单为准")
        self.assertEqual(set(result["data"]["材料状态"].values()), {"待核"})


if __name__ == "__main__":
    unittest.main()
