# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""What every outreach record shares: it belongs to one missionary, and links only to that missionary's work.

Projects, activities, partners, target areas, groups, lessons, decisions and the other outreach lists each
name a missionary, so a missionary reads only their own (missionsit.missionary_scope). A record that a
Missionary makes is under their own name (fill_own_missionary). A partner or a milestone takes its
missionary from its project, and a follow-up from its decision, which the user must be able to read. A link field checks only that the record exists, so each record also refuses a
project, group, campaign or other outreach record of another missionary.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class OutreachRecord(Document):
	"""A record of one missionary's outreach."""

	# Link fields to other outreach records, which must be the same missionary's; set by each list.
	linked: tuple[str, ...] = ()
	# (start field, end field) that must not run backwards; set by each list.
	date_range: tuple[str, str] | None = None
	# The link field whose record gives this record its missionary, such as a milestone's project.
	parent_link: str | None = None

	def before_validate(self):
		if self.parent_link and self.get(self.parent_link):
			doctype, name = self.meta.get_field(self.parent_link).options, self.get(self.parent_link)
			# Frappe checks the create permission before the missionary is filled in here, so check the parent.
			if not self.flags.ignore_permissions:
				frappe.has_permission(doctype, "read", name, throw=True)
			self.missionary = frappe.db.get_value(doctype, name, "missionary")

	def validate(self):
		self.check_links_in_reach()
		self.check_date_range()

	def check_links_in_reach(self) -> None:
		"""Refuse a linked outreach record of another missionary."""
		for fieldname in self.linked:
			value = self.get(fieldname)
			if not value:
				continue
			doctype = self.meta.get_field(fieldname).options
			if frappe.db.get_value(doctype, value, "missionary") != self.missionary:
				title = frappe.db.get_value(doctype, value, frappe.get_meta(doctype).get_title_field())
				frappe.throw(
					_("{0} {1} belongs to another missionary.").format(
						_(self.meta.get_label(fieldname)), title or value
					),
					frappe.PermissionError,
				)

	def check_date_range(self) -> None:
		"""Refuse an end before its start."""
		if not self.date_range:
			return
		start, end = self.date_range
		if self.get(start) and self.get(end) and getdate(self.get(end)) < getdate(self.get(start)):
			frappe.throw(
				_("{0} cannot be before {1}.").format(
					_(self.meta.get_label(end)), _(self.meta.get_label(start))
				)
			)
