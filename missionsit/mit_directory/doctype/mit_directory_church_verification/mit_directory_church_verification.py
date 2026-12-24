# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

from missionsit.missionary_scope import ADMIN_ROLES, reach_conditions
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	churches_for,
	has_full_directory_access,
	own_church_names,
)

VERIFICATION = "Mit Directory Church Verification"
# What the church takes from its newest verification.
COPIED_FROM = ("church", "verified_on", "verified_by", "outcome")


class MitDirectoryChurchVerification(Document):
	def validate(self):
		self._keep_verifier()
		self._refuse_a_later_day()
		# Verifying a church is contributing to the shared profiles:
		# limited to admins, approved missionaries, and a
		# missionary's own churches.
		user = frappe.session.user
		if user == "Administrator" or has_full_directory_access(user):
			return
		if self.church in own_church_names(user):
			return
		frappe.throw(_("Only approved missionaries can verify church information."))

	def on_update(self):
		# Not for an old verification saved unchanged: the church's status may have been set by hand since.
		before = self.get_doc_before_save()
		if before and not any(self.has_value_changed(field) for field in COPIED_FROM):
			return
		if before and before.church != self.church:
			copy_newest_verification(before.church)
		copy_newest_verification(
			self.church, found_by=self.name if self.has_value_changed("outcome") else None
		)

	def after_delete(self):
		copy_newest_verification(self.church)

	def _keep_verifier(self):
		"""The name on a verification is that of the person who recorded it. An admin can enter one for
		somebody else."""
		if set(ADMIN_ROLES) & set(frappe.get_roles()):
			return
		before = self.get_doc_before_save()
		self.verified_by = before.verified_by if before else frappe.session.user

	def _refuse_a_later_day(self):
		if (
			self.verified_on
			and (self.is_new() or self.has_value_changed("verified_on"))
			and getdate(self.verified_on) > getdate(today())
		):
			frappe.throw(_("A verification cannot be dated after today."))


def copy_newest_verification(church: str, found_by: str | None = None) -> None:
	"""Put on *church* who last verified it and when, and the status that they found. A verification is
	the record of each visit or call; the church shows the newest by date. The status may have been set by
	hand since, so it changes only when another verification is the newest now, or when the outcome of the
	newest is new (*found_by*). With none left it stays as it is."""
	found = frappe.get_all(
		VERIFICATION,
		filters={"church": church},
		fields=["name", "verified_on", "verified_by", "outcome"],
		order_by="verified_on desc, creation desc",
		limit=1,
	)
	newest = found[0] if found else frappe._dict()
	values = {"last_verified": newest.verified_on, "verified_by": newest.verified_by}
	shown = frappe.db.get_value("Mit Directory Church", church, "last_verified")
	if newest.outcome and (newest.name == found_by or newest.verified_on != shown):
		values["status"] = "Closed" if newest.outcome == "Closed" else "Active"
	frappe.db.set_value("Mit Directory Church", church, values)


def get_permission_query_conditions(user=None):
	"""A verification is as closed as the full profile of its church, and names the person who recorded it.
	A missionary without access to the directory reads those of their own churches and their own ones."""
	user = user or frappe.session.user
	conditions = reach_conditions(f"`tab{VERIFICATION}`.`church`", churches_for(user))
	if conditions and "Missionary" in frappe.get_roles(user):
		return f"({conditions} or `tab{VERIFICATION}`.`owner` = {frappe.db.escape(user)})"
	return conditions


def has_permission(doc, ptype=None, user=None):
	"""The same rules as the list. A new verification is checked in validate, which names the reason."""
	user = user or frappe.session.user
	churches = churches_for(user)
	if churches is None or doc.church in churches:
		return True
	return "Missionary" in frappe.get_roles(user) and (doc.is_new() or doc.owner == user)
