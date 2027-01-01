# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the AI switch and the rules that missionsit adds to Flow (missionsit.ai.flow_switch) and the
privacy label on Flow Model (missionsit.ai.flow_models)."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.ai import flow_models, flow_switch
from missionsit.ai.switch import SETTINGS, has_flow

FLOW_USER = "flow-gov-test@example.com"


def set_settings(**values) -> None:
	for field, value in values.items():
		frappe.db.set_single_value(SETTINGS, field, value)
	frappe.db.value_cache.pop(SETTINGS, None)
	frappe.clear_document_cache(SETTINGS, SETTINGS)


class TestFlowSwitch(IntegrationTestCase):
	def setUp(self):
		if not has_flow():
			self.skipTest("This Frappe has no Flow.")
		set_settings(enabled=0, allow_public_agents=0, allow_chats_for_everyone=0)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.db.value_cache.pop(SETTINGS, None)
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def new_session(self, **values):
		return frappe.get_doc(
			{"doctype": "Flow Session", "source": "Manual", "approval_mode": "Auto", **values}
		)

	def test_new_chat_refused_while_ai_is_off(self):
		with self.assertRaises(frappe.PermissionError):
			flow_switch.check_new_session(self.new_session())

	def test_new_chat_asks_while_ai_is_on(self):
		set_settings(enabled=1)
		session = self.new_session()
		flow_switch.check_new_session(session)
		self.assertEqual(session.approval_mode, "Ask")

	def test_trigger_chat_keeps_its_mode(self):
		set_settings(enabled=1)
		session = self.new_session(source="Trigger")
		flow_switch.check_new_session(session)
		self.assertEqual(session.approval_mode, "Auto")

	def test_guest_chat_refused_unless_public_agents_allowed(self):
		set_settings(enabled=1)
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			flow_switch.check_new_session(self.new_session())
		self.assertFalse(flow_switch.has_session_permission(self.new_session(), "read", "Guest"))
		set_settings(allow_public_agents=1)
		flow_switch.check_new_session(self.new_session())

	def test_public_agent_refused_unless_allowed(self):
		agent = frappe.get_doc({"doctype": "Flow Agent", "public": 1, "enabled": 1})
		with self.assertRaises(frappe.ValidationError):
			flow_switch.check_agent(agent)
		set_settings(allow_public_agents=1)
		flow_switch.check_agent(agent)

	def test_agents_closed_while_ai_is_off(self):
		agent = frappe.get_doc({"doctype": "Flow Agent"})
		self.assertFalse(flow_switch.has_agent_permission(agent, "read", "Administrator"))
		self.assertEqual(flow_switch.agent_query_conditions(), "1 = 0")
		set_settings(enabled=1)
		self.assertTrue(flow_switch.has_agent_permission(agent, "read", "Administrator"))
		self.assertEqual(flow_switch.agent_query_conditions(), "")

	def test_chat_open_to_everyone_stays_private(self):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": FLOW_USER,
				"first_name": "Flow Gov",
				"send_welcome_email": 0,
				"roles": [{"role": "Flow User"}],
			}
		).insert(ignore_permissions=True)
		session = self.new_session(owner="Administrator", general_access="Everyone")
		session.name = "flow-gov-test-session"
		self.assertTrue(flow_switch.is_open_only_through_everyone(session, FLOW_USER))
		self.assertFalse(flow_switch.has_session_permission(session, "read", FLOW_USER))
		self.assertFalse(flow_switch.is_open_only_through_everyone(session, "Administrator"))

		set_settings(allow_chats_for_everyone=1)
		self.assertFalse(flow_switch.is_open_only_through_everyone(session, FLOW_USER))

		set_settings(allow_chats_for_everyone=0)
		session.general_access = "Restricted"
		self.assertFalse(flow_switch.is_open_only_through_everyone(session, FLOW_USER))

	def test_enabled_trigger_refused_while_ai_is_off(self):
		trigger = frappe.get_doc({"doctype": "Flow Trigger", "enabled": 1})
		with self.assertRaises(frappe.ValidationError):
			flow_switch.check_trigger(trigger)
		trigger.enabled = 0
		flow_switch.check_trigger(trigger)

	def test_trigger_warnings(self):
		trigger = frappe.get_doc(
			{"doctype": "Flow Trigger", "target_doctype": "Mit Prayer Request", "run_as": "Administrator"}
		)
		self.assertEqual(len(flow_switch.get_trigger_warnings(trigger)), 2)
		trigger.update({"target_doctype": "Mit Configs Faq", "run_as": FLOW_USER})
		self.assertEqual(flow_switch.get_trigger_warnings(trigger), [])

	def test_knowledge_source_on_blocked_doctype_refused(self):
		set_settings(enabled=1)
		flow_switch.fill_blocked_knowledge_doctypes()
		source = frappe.get_doc(
			{
				"doctype": "Flow Knowledge Source",
				"source_type": "DocType",
				"reference_doctype": "Mit Contacts Supporter",
			}
		)
		with self.assertRaises(frappe.ValidationError):
			flow_switch.check_knowledge_source(source)

		source.reference_doctype = "Mit Configs Faq"
		flow_switch.check_knowledge_source(source)

	def test_knowledge_source_refused_while_ai_is_off(self):
		source = frappe.get_doc(
			{"doctype": "Flow Knowledge Source", "source_type": "Text", "content": "Hello"}
		)
		with self.assertRaises(frappe.ValidationError):
			flow_switch.check_knowledge_source(source)

	def test_recommended_list(self):
		recommended = set(flow_switch.get_recommended_knowledge_doctypes())
		for doctype in ("Mit Directory Missionaries", "Mit Stewardship Donation", "Mit Prayer Team Member"):
			self.assertIn(doctype, recommended)
		for doctype in ("Flow Session", "Contact", "Contact Email", "User"):
			self.assertIn(doctype, recommended)
		for doctype in (*flow_switch.PUBLIC_AND_SETUP_DOCTYPES, "Mit Configs Settings"):
			self.assertNotIn(doctype, recommended)

	def test_recommended_list_keeps_rows(self):
		settings = frappe.get_single(SETTINGS)
		settings.set("blocked_knowledge_doctypes", [{"document_type": "Mit Configs Faq"}])
		settings.save()
		added = flow_switch.add_recommended_knowledge_doctypes(frappe.get_single(SETTINGS))
		blocked = frappe.get_single(SETTINGS).blocked_doctypes
		self.assertIn("Mit Configs Faq", blocked)
		self.assertEqual(len(blocked), added + 1)

	def test_switch_is_stamped(self):
		settings = frappe.get_single(SETTINGS)
		settings.enabled = 1
		settings.save()
		self.assertEqual(settings.enabled_by, "Administrator")
		self.assertTrue(settings.enabled_on)


class TestFlowModelLabel(IntegrationTestCase):
	def setUp(self):
		if not has_flow():
			self.skipTest("This Frappe has no Flow.")
		flow_models.add_privacy_label_field()

	def tearDown(self):
		frappe.db.rollback()

	def test_label_is_stamped_when_it_changes(self):
		model = frappe.get_doc({"doctype": "Flow Model"})
		flow_models.stamp_privacy_label(model)
		self.assertIsNone(model.get(flow_models.BY_FIELD))

		model.set(flow_models.LABEL_FIELD, "Local")
		flow_models.stamp_privacy_label(model)
		self.assertEqual(model.get(flow_models.BY_FIELD), "Administrator")
		self.assertTrue(model.get(flow_models.ON_FIELD))


class TestFlowRunsAndKnowledge(IntegrationTestCase):
	def setUp(self):
		if not has_flow():
			self.skipTest("This Frappe has no Flow.")
		set_settings(enabled=0, allow_public_agents=0, allow_chats_for_everyone=0)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.db.value_cache.pop(SETTINGS, None)
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def test_chat_cannot_go_on_while_ai_is_off(self):
		run = frappe.get_doc({"doctype": "Flow Run", "status": "Running"})
		with self.assertRaises(frappe.PermissionError):
			flow_switch.check_new_run(run)
		set_settings(enabled=1)
		flow_switch.check_new_run(run)

	def test_guest_chat_cannot_go_on_unless_public_agents_allowed(self):
		set_settings(enabled=1)
		frappe.set_user("Guest")
		run = frappe.get_doc({"doctype": "Flow Run", "status": "Running"})
		with self.assertRaises(frappe.PermissionError):
			flow_switch.check_new_run(run)
		set_settings(allow_public_agents=1)
		flow_switch.check_new_run(run)

	def test_any_ai_memory_stays_with_its_user(self):
		memory = frappe.get_doc({"doctype": "Flow Agent Memory", "scope": "Agent", "source": "Feedback"})
		flow_switch.keep_memory_per_user(memory)
		self.assertEqual((memory.scope, memory.user), ("User", "Administrator"))

	def test_blocked_source_cannot_be_resynced(self):
		set_settings(enabled=1)
		blocked = frappe.get_doc(
			{"doctype": "Flow Knowledge Source", "source_type": "DocType", "reference_doctype": "Mit Trips"}
		)
		self.assertFalse(flow_switch.has_knowledge_source_permission(blocked, "write"))
		self.assertTrue(flow_switch.has_knowledge_source_permission(blocked, "read"))
		self.assertTrue(flow_switch.has_knowledge_source_permission(blocked, "delete"))

		text = frappe.get_doc({"doctype": "Flow Knowledge Source", "source_type": "Text"})
		self.assertTrue(flow_switch.has_knowledge_source_permission(text, "write"))
		set_settings(enabled=0)
		self.assertFalse(flow_switch.has_knowledge_source_permission(text, "write"))

	def test_missions_doctypes_are_always_blocked(self):
		settings = frappe.get_single(SETTINGS)
		settings.set("blocked_knowledge_doctypes", [])
		settings.save()
		blocked = flow_switch.get_blocked_knowledge_doctypes()
		self.assertIn("Mit Contacts Supporter", blocked)
		self.assertNotIn("Mit Configs Faq", blocked)

	def test_sync_pauses_on_blocked_sources_and_when_ai_is_off(self):
		set_settings(enabled=1)
		base = frappe.get_doc({"doctype": "Flow Knowledge Base", "title": "Flow Gov Test"})
		base.db_insert()
		sources = {}
		for doctype in ("Mit Configs Faq", "Mit Trips"):
			source = frappe.get_doc(
				{
					"doctype": "Flow Knowledge Source",
					"title": doctype,
					"knowledge_base": base.name,
					"source_type": "DocType",
					"reference_doctype": doctype,
					"auto_sync": 1,
				}
			)
			source.set_new_name()
			source.db_insert()
			sources[doctype] = source.name

		def auto_sync(doctype):
			return frappe.db.get_value("Flow Knowledge Source", sources[doctype], "auto_sync")

		self.assertEqual(flow_switch.pause_knowledge_sync(), 1)
		self.assertEqual((auto_sync("Mit Configs Faq"), auto_sync("Mit Trips")), (1, 0))

		set_settings(enabled=0)
		self.assertEqual(flow_switch.pause_knowledge_sync(), 1)
		self.assertEqual(auto_sync("Mit Configs Faq"), 0)
