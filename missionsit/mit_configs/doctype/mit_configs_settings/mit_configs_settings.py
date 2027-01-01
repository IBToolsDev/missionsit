# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Configs Settings: the settings that belong to no one module, one tab each.

- AI: the master AI switch and the rules that missionsit adds to Flow (missionsit.ai.switch,
  missionsit.ai.flow_switch).
- Editor: the letter editor's default look, each missionary's style, the blocks it offers and the doctypes that
  have it (missionsit.mit_configs.editor).
- FAQ and Help Articles: the questions and how-to articles, which stay their own lists. The tabs show them.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from missionsit.mit_configs.editor import renderer
from missionsit.mit_configs.editor.api import ensure_blocks_field

FAQ = "Mit Configs Faq"
ARTICLE = "Help Article"


class MitConfigsSettings(Document):
	"""The AI switch, the letter editor and the help, on one settings page."""

	@property
	def blocked_doctypes(self) -> set[str]:
		"""The doctypes in Blocked from Flow Knowledge."""
		return {row.document_type for row in self.blocked_knowledge_doctypes}

	def onload(self):
		from missionsit.ai.switch import get_connected_apps, get_setting

		self.set_onload("mcp_open", get_setting("enable_mcp", "System Settings"))
		self.set_onload("connected_apps", get_connected_apps())
		self.set_onload("help", get_help())

	def validate(self):
		self.stamp_switch()
		self.validate_editor()

	def on_update(self):
		"""Turning AI off closes Frappe's MCP server at once, and every save stops Flow's daily sync of
		the knowledge sources that must not read (missionsit.ai.switch, missionsit.ai.flow_switch). A doctype
		given the editor gets its blocks table."""
		from missionsit.ai.flow_switch import pause_knowledge_sync

		if not self.enabled:
			from missionsit.ai.switch import close_mcp

			close_mcp()
		pause_knowledge_sync()
		for row in self.doctypes:
			if row.enabled:
				ensure_blocks_field(row.document_type, row.blocks_field or "blocks", row.legacy_field)

	def stamp_switch(self):
		"""Record who last turned AI on or off, and when. A save that keeps the switch keeps the stamp."""
		before = self.get_doc_before_save()
		if bool(self.enabled) != bool(before and before.enabled):
			self.enabled_by = frappe.session.user
			self.enabled_on = now_datetime()
		elif before:
			self.enabled_by = before.enabled_by
			self.enabled_on = before.enabled_on

	def validate_editor(self) -> None:
		"""The Editor tab: its blocks, the doctypes that have the editor, and one style a missionary."""
		self.validate_blocks()
		seen = set()
		for row in self.doctypes:
			if row.document_type in seen:
				frappe.throw(_("Row {0}: {1} is listed twice.").format(row.idx, row.document_type))
			seen.add(row.document_type)
			if frappe.get_meta(row.document_type).istable or frappe.get_meta(row.document_type).issingle:
				frappe.throw(
					_("Row {0}: a letter needs a normal doctype, not a table or a single.").format(row.idx)
				)
			bad = [t for t in renderer._lines(row.block_types) if t not in renderer.BLOCK_TYPES]
			if bad:
				frappe.throw(
					_("Row {0}: unknown block types {1}. Use: {2}").format(
						row.idx, ", ".join(bad), ", ".join(renderer.BLOCK_TYPES)
					)
				)
			if not (
				row.output_email or row.output_pdf or row.output_print or row.output_web or row.output_sms
			):
				frappe.throw(_("Row {0}: choose at least one output.").format(row.idx))
		missionaries = [row.missionary for row in self.styles]
		if len(missionaries) != len(set(missionaries)):
			frappe.throw(_("Each missionary can have only one style."))

	def add_standard_blocks(self) -> None:
		"""Give each standard block type its row in the Blocks section, active, so it always shows them all."""
		listed = {row.block_type for row in self.palette if row.is_standard}
		for block_type in renderer.BLOCK_TYPES:
			if block_type not in listed:
				self.append(
					"palette",
					{"label": block_type, "block_type": block_type, "is_standard": 1, "is_active": 1},
				)

	def validate_blocks(self) -> None:
		self.add_standard_blocks()
		for row in self.palette:
			if row.is_group and not row.group_key:
				row.group_key = frappe.generate_hash(length=10)
		groups = {row.group_key for row in self.palette if row.is_group}
		standard, labels = set(), set()
		for row in self.palette:
			if row.is_group:
				self.validate_group(row, labels)
				continue
			if row.in_group not in groups:
				row.in_group = None
			if row.block_type not in renderer.BLOCK_TYPES:
				frappe.throw(_("Block {0}: choose a block type.").format(row.label or row.idx))
			if row.in_group:
				row.is_standard = 0  # a group holds copies, so the standard block stays offered alone
				row.label = (row.label or "").strip() or row.block_type
				continue
			if row.is_standard:
				if row.block_type in standard:
					frappe.throw(_("The standard block {0} is listed twice.").format(row.block_type))
				standard.add(row.block_type)
				row.label = row.block_type
				for field in renderer.BLOCK_FIELDS[1:]:
					row.set(field, None)
				continue
			row.label = self.unique_label(row, labels)

	def validate_group(self, row, labels: set) -> None:
		"""A group is a name and its blocks: no type, content or group of its own."""
		row.label = self.unique_label(row, labels)
		row.update({"block_type": None, "is_standard": 0, "in_group": None})
		for field in renderer.BLOCK_FIELDS[1:]:
			row.set(field, None)

	@staticmethod
	def unique_label(row, labels: set) -> str:
		"""*row*'s name, trimmed; blocks and groups the editor lists each need their own."""
		label = (row.label or "").strip()
		if not label:
			frappe.throw(_("Block {0}: give the block a name.").format(row.idx))
		if label.casefold() in labels:
			frappe.throw(_("Two blocks are called {0}. Give each block its own name.").format(label))
		labels.add(label.casefold())
		return label


def get_help() -> dict:
	"""The questions and the how-to articles the person may read, for the FAQ and Help Articles tabs."""
	found = {"faqs": None, "articles": None}
	if frappe.has_permission(FAQ, "read"):
		found["faqs"] = frappe.get_list(
			FAQ,
			fields=["name", "question", "category", "is_published", "answer"],
			order_by="sort_order asc, creation asc",
		)
		for row in found["faqs"]:
			row["has_answer"] = bool(row.pop("answer"))
		found["can_add_faq"] = frappe.has_permission(FAQ, "create")
	if frappe.db.exists("DocType", ARTICLE) and frappe.has_permission(ARTICLE, "read"):
		found["articles"] = frappe.get_list(
			ARTICLE, fields=["name", "title", "category", "published", "modified"], order_by="modified desc"
		)
		found["can_add_article"] = frappe.has_permission(ARTICLE, "create")
	return found
