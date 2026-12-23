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

from missionsit.missionary_scope import (
	READ_TYPES,
	care_missionaries_for,
	is_new,
	is_organization_admin,
	missionaries_for,
	missionary_for,
	reach_conditions,
)


class MitDirectoryMissionaries(Document):
	"""One missionary's own record."""

	def validate(self):
		self._keep_own_user()
		self._keep_one_record_per_user()

	def _keep_one_record_per_user(self):
		"""Each login keeps one Missionary record: it is the one that the login's records are under."""
		if not self.user:
			return
		other = frappe.db.get_value(
			self.doctype, {"user": self.user, "name": ["!=", self.name]}, "missionary_name"
		)
		if other:
			frappe.throw(_("{0} already has a Missionary record: {1}.").format(self.user, other))

	def _keep_own_user(self):
		"""A Missionary's own record names their own user, and they cannot hand it to another."""
		if missionary_for(frappe.session.user) is None:
			return
		if self.is_new() and not self.user:
			self.user = frappe.session.user
		if self.user != frappe.session.user:
			frappe.throw(_("Your Missionary record must keep your own user."), frappe.PermissionError)


def get_permission_query_conditions(user: str | None = None) -> str:
	"""permission_query_conditions: a Missionary's own record, or an Organization Admin's missionaries.
	Member Care reads them all."""
	return reach_conditions("`tabMit Directory Missionaries`.`name`", care_missionaries_for(user))


def has_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the same records as the list. A Missionary creates a record only when they have none."""
	missionaries = care_missionaries_for(user) if ptype in READ_TYPES else missionaries_for(user)
	if missionaries is None:
		return True
	if is_new(doc, ptype):
		return is_organization_admin(user) or not missionaries
	return doc.name in missionaries
