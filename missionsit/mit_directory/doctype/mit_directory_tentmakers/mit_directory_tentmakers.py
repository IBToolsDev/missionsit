# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tentmaker: one tentmaker's own record, which their jobs and skills name as their tentmaker.

A tentmaker works a trade or runs a business abroad, and the work gives them a reason to live there. A
Tentmaker user reads and changes only the record whose User is theirs (missionsit.tentmaker_scope).
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import check_church_in_reach
from missionsit.tentmaker_scope import tentmaker_for


class MitDirectoryTentmakers(Document):
	"""One tentmaker's own record."""

	def validate(self):
		self._keep_own_user()
		self._keep_one_record_per_user()
		self._keep_own_missionary_record()
		if self.has_value_changed("sending_church"):
			check_church_in_reach(self, "sending_church")

	def _keep_own_user(self):
		"""A Tentmaker cannot hand their record to another user."""
		if tentmaker_for(frappe.session.user) is None:
			return
		if self.user != frappe.session.user:
			frappe.throw(_("Your Tentmaker record must keep your own user."), frappe.PermissionError)

	def _keep_own_missionary_record(self):
		"""A Tentmaker links only their own Missionary record, the one whose User is theirs."""
		if tentmaker_for(frappe.session.user) is None or not self.missionary:
			return
		before = self.get_doc_before_save()
		if before and before.missionary == self.missionary:
			return
		if frappe.db.get_value("Mit Directory Missionaries", self.missionary, "user") != frappe.session.user:
			frappe.throw(_("Link only your own Missionary record."), frappe.PermissionError)

	def _keep_one_record_per_user(self):
		"""Each login keeps one Tentmaker record."""
		if not self.user:
			return
		other = frappe.db.get_value(
			self.doctype, {"user": self.user, "name": ["!=", self.name]}, "tentmaker_name"
		)
		if other:
			frappe.throw(_("{0} already has a Tentmaker record: {1}.").format(self.user, other))
