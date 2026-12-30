# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Missionary: one missionary's own record, which every other missionsit record names as its missionary.

A Missionary user reads and changes only the record whose User is theirs, and may create it when they
have none yet. An Organization Admin reads the missionaries of the organizations they administer. System
Managers read every missionary.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import is_new, missionary_for
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import check_church_in_reach


class MitDirectoryMissionaries(Document):
	"""One missionary's own record."""

	def validate(self):
		self._keep_own_user()
		if self.has_value_changed("sending_church"):
			check_church_in_reach(self, "sending_church")

	def _keep_own_user(self):
		"""A Missionary cannot hand their record to another user."""
		if missionary_for(frappe.session.user) is None:
			return
		if self.user != frappe.session.user:
			frappe.throw(_("Your Missionary record must keep your own user."), frappe.PermissionError)


def get_permission_query_conditions(user: str | None = None) -> str:
	"""permission_query_conditions: a Missionary's own record, or an Organization Admin's missionaries."""
	user = user or frappe.session.user
	roles = frappe.get_roles(user)
	if "System Manager" in roles:
		return ""
	if "Organization Admin" in roles:
		organizations = _organizations_of(user)
		if not organizations:
			return "1=0"
		return f"`tabMit Directory Missionaries`.`organization` in ({', '.join(map(frappe.db.escape, organizations))})"
	missionary = missionary_for(user)
	if missionary is None:
		return ""
	if not missionary:
		return "1=0"
	return f"`tabMit Directory Missionaries`.`name` = {frappe.db.escape(missionary)}"


def has_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a Missionary opens only their own record, and creates one only when they have none."""
	missionary = missionary_for(user or frappe.session.user)
	if missionary is None:
		return True
	if is_new(doc, ptype):
		return not missionary
	return bool(missionary) and doc.name == missionary


def _organizations_of(user: str) -> list[str]:
	"""The organizations whose admin is *user*."""
	return frappe.get_all("Mit Directory Organizations", filters={"admin_user": user}, pluck="name")
