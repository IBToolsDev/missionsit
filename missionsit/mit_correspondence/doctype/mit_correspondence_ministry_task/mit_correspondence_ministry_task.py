# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Ministry Task: an action item for a missionary's supporter or other contact."""

import frappe
from frappe.model.document import Document


class MitCorrespondenceMinistryTask(Document):
	"""An action item for a missionary's supporter or other contact."""

	def validate(self):
		self._sync_missionary_from_supporter()
		self._check_contact()
		if self.status == "Completed" and not self.completed_on:
			self.completed_on = frappe.utils.now()

	def _sync_missionary_from_supporter(self):
		"""Set missionary from the supporter record when not already set."""
		if not self.missionary and self.supporter:
			self.missionary = frappe.db.get_value("Mit Contacts Supporter", self.supporter, "missionary")

	def _check_contact(self):
		"""Set missionary from the contact when not already set, and refuse another missionary's contact.

		A Missionary reads only their own contacts (missionsit.missionary_scope), so a task must not
		name a contact of another missionary."""
		if not self.contact_doctype:
			self.contact = None
			return
		if not self.contact:
			return
		owner = frappe.db.get_value(self.contact_doctype, self.contact, "missionary")
		if not self.missionary:
			self.missionary = owner
		elif owner != self.missionary:
			frappe.throw(
				frappe._("{0} {1} belongs to another missionary.").format(
					frappe._(self.contact_doctype), self.contact
				),
				frappe.PermissionError,
			)


def get_permission_query_conditions(user: str) -> str:
	"""Limit Missionary role users to tasks for their own missionary."""
	if "System Manager" in frappe.get_roles(user):
		return ""
	if "Missionary" not in frappe.get_roles(user):
		return ""
	missionary = frappe.db.get_value("Mit Directory Missionaries", {"user": user}, "name")
	if not missionary:
		return "1=0"
	return f"`tabMit Correspondence Ministry Task`.`missionary` = {frappe.db.escape(missionary)}"


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	"""Allow Missionary role only for records linked to their missionary."""
	if "System Manager" in frappe.get_roles(user):
		return True
	missionary = frappe.db.get_value("Mit Directory Missionaries", {"user": user}, "name")
	return doc.missionary == missionary
