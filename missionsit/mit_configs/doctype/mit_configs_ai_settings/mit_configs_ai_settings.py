# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Mit Configs AI Settings: the master AI switch and the rules that missionsit adds to Flow
(missionsit.ai.flow_switch)."""

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime


class MitConfigsAISettings(Document):
	"""The master AI switch, what Flow may share, and the doctypes blocked from Flow knowledge."""

	@property
	def blocked_doctypes(self) -> set[str]:
		"""The doctypes in Blocked from Flow Knowledge."""
		return {row.document_type for row in self.blocked_knowledge_doctypes}

	def onload(self):
		from missionsit.ai.switch import get_connected_apps, get_setting

		self.set_onload("mcp_open", get_setting("enable_mcp", "System Settings"))
		self.set_onload("connected_apps", get_connected_apps())

	def validate(self):
		self.stamp_switch()

	def on_update(self):
		"""Turning AI off closes Frappe's MCP server at once, and every save stops Flow's daily sync of
		the knowledge sources that must not read (missionsit.ai.switch, missionsit.ai.flow_switch)."""
		from missionsit.ai.flow_switch import pause_knowledge_sync

		if not self.enabled:
			from missionsit.ai.switch import close_mcp

			close_mcp()
		pause_knowledge_sync()

	def stamp_switch(self):
		"""Record who last turned AI on or off, and when. A save that keeps the switch keeps the stamp."""
		before = self.get_doc_before_save()
		if bool(self.enabled) != bool(before and before.enabled):
			self.enabled_by = frappe.session.user
			self.enabled_on = now_datetime()
		elif before:
			self.enabled_by = before.enabled_by
			self.enabled_on = before.enabled_on
