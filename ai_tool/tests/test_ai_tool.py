# Copyright 2026 Dixmit
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from freezegun import freeze_time

from odoo.tests.common import TransactionCase


class TestAiTool(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Test Partner"})

    def test_tool(self):
        definition = self.env.ref("ai_tool.current_date")._get_tool_definition()
        self.assertEqual(definition["inputSchema"]["type"], "object")
        self.assertEqual(definition["outputSchema"]["type"], "object")

    def test_get_date_tool(self):
        with freeze_time("2024-01-01"):
            tool = self.env.ref("ai_tool.current_date")
            result = tool._execute_tool(record=tool)
            self.assertEqual(result["date"], "2024-01-01")

    def test_post_message_tool(self):
        partner = self.partner
        messages = partner.message_ids
        tool = self.env.ref("ai_tool.post_message")
        tool._execute_tool(message="Hello World", record=partner)
        self.assertEqual(len(partner.message_ids), len(messages) + 1)
        self.assertRegex((partner.message_ids - messages).body, "Hello World")

    def test_tool_no_record(self):
        tool = self.env.ref("ai_tool.post_message")
        with self.assertRaises(ValueError):
            tool._execute_tool(message="Hello World")

    def test_post_message_tool_no_record(self):
        tool = self.env.ref("ai_tool.post_message")
        tool.kind = "generic"
        with self.assertRaises(ValueError):
            tool._execute_tool(message="Hello World", record=self.partner)

    def test_post_message_tool_record_different_model(self):
        tool = self.env.ref("ai_tool.post_message")
        tool.kind = "record"
        with self.assertRaises(ValueError):
            tool._execute_tool(message="Hello World", record=self.partner)

    def test_tool_as_internal_user(self):
        """A plain internal user cannot read ir.model, but can use tools."""
        user = self.env["res.users"].create(
            {
                "name": "AI Tool Internal User",
                "login": "ai_tool_internal_user",
                "group_ids": [(6, 0, [self.env.ref("base.group_user").id])],
            }
        )
        tool = self.env.ref("ai_tool.current_date").with_user(user)
        # Make sure the ir.model row has to be read with the user's rights,
        # as in a new HTTP request, instead of coming from the cache.
        self.assertTrue(tool.model_id)
        self.env["ir.model"].invalidate_model()
        self.assertFalse(tool.env["ir.model"].has_access("read"))
        self.assertEqual(tool._get_tool_definition()["name"], "get_date")
        with freeze_time("2024-01-01"):
            self.assertEqual(tool._execute_tool()["date"], "2024-01-01")
