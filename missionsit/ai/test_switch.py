# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the master AI switch over Frappe's MCP server (missionsit.ai.switch)."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.ai import switch
from missionsit.ai.switch import SETTINGS

MISSIONARY_USER = "mcp-missionary@example.com"
AI_USER = "mcp-ai-user@example.com"


def set_ai(on: bool) -> None:
	frappe.db.set_single_value(SETTINGS, "enabled", int(on))
	frappe.db.value_cache.pop(SETTINGS, None)


def set_mcp(on: bool) -> None:
	from frappe.core.doctype.system_settings.system_settings import clear_system_settings_cache

	frappe.db.set_single_value("System Settings", "enable_mcp", int(on))
	clear_system_settings_cache()


def is_mcp_open() -> bool:
	return switch.get_setting("enable_mcp", "System Settings")


def make_user(email: str, roles: list[str]) -> str:
	frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": email.split("@")[0],
			"send_welcome_email": 0,
			"roles": [{"role": role} for role in roles],
		}
	).insert(ignore_permissions=True)
	return email


class TestMCPSwitch(IntegrationTestCase):
	def setUp(self):
		if not frappe.get_meta("System Settings").has_field("enable_mcp"):
			self.skipTest("This Frappe has no MCP server.")
		set_ai(False)
		set_mcp(True)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.request = None
		frappe.db.rollback()
		frappe.db.value_cache.pop(SETTINGS, None)
		frappe.db.value_cache.pop("System Settings", None)

	def test_migrate_closes_mcp_while_ai_is_off(self):
		self.assertTrue(switch.close_mcp_while_ai_off())
		self.assertFalse(is_mcp_open())

	def test_migrate_leaves_mcp_while_ai_is_on(self):
		set_ai(True)
		self.assertFalse(switch.close_mcp_while_ai_off())
		self.assertTrue(is_mcp_open())

	def test_turning_ai_off_closes_mcp(self):
		set_ai(True)
		settings = frappe.get_single(SETTINGS)
		settings.enabled = 0
		settings.save()
		self.assertFalse(is_mcp_open())

	def test_cannot_open_mcp_while_ai_is_off(self):
		set_mcp(False)
		system_settings = frappe.get_single("System Settings")
		system_settings.enable_mcp = 1
		with self.assertRaises(frappe.ValidationError):
			switch.refuse_mcp_while_ai_off(system_settings)

		set_ai(True)
		switch.refuse_mcp_while_ai_off(system_settings)

	def test_install_tells_system_managers_when_it_closes_mcp(self):
		before = frappe.db.count("Notification Log")
		switch.close_mcp_and_tell_system_managers()
		self.assertGreater(frappe.db.count("Notification Log"), before)

		before = frappe.db.count("Notification Log")
		switch.close_mcp_and_tell_system_managers()
		self.assertEqual(frappe.db.count("Notification Log"), before)

	def test_only_ai_roles_reach_mcp(self):
		missionary = make_user(MISSIONARY_USER, ["Missionary"])
		ai_user = make_user(AI_USER, ["Missionary", switch.AI_USER_ROLE])

		frappe.local.request = frappe._dict(path=switch.MCP_PATH + "/")
		frappe.set_user(missionary)
		with self.assertRaises(frappe.PermissionError):
			switch.refuse_mcp_to_other_users()

		frappe.set_user(ai_user)
		switch.refuse_mcp_to_other_users()

		frappe.local.request = frappe._dict(path="/api/method/ping")
		frappe.set_user(missionary)
		switch.refuse_mcp_to_other_users()

	def test_new_mcp_app_is_for_ai_roles_only(self):
		client = frappe.new_doc("OAuth Client")
		client.scopes = switch.MCP_SCOPE
		switch.limit_new_app_to_ai_roles(client)
		self.assertEqual({row.role for row in client.allowed_roles}, set(switch.AI_ROLES))

		other = frappe.new_doc("OAuth Client")
		other.scopes = "all openid"
		switch.limit_new_app_to_ai_roles(other)
		self.assertEqual(other.allowed_roles, [])

		client = frappe.new_doc("OAuth Client")
		client.append("allowed_roles", {"role": "System Manager"})
		switch.limit_new_app_to_ai_roles(client)
		self.assertEqual([row.role for row in client.allowed_roles], ["System Manager"])

	def test_first_connection_tells_system_managers(self):
		token = frappe._dict(name="mcp-test-token", user=AI_USER, client="mcp-test-client")
		before = frappe.db.count("Notification Log")
		switch.tell_system_managers_of_new_ai_app(token)
		self.assertGreater(frappe.db.count("Notification Log"), before)
