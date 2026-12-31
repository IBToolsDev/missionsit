# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	get_permission_query_conditions as church_conditions,
)
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	has_full_directory_access,
	is_member_of,
	own_church_names,
)

VERIFICATION = "Mit Directory Church Verification"
CHURCH = "Mit Directory Church"
# What the church takes from its newest verification.
COPIED_FROM = ("church", "verified_on", "verified_by", "outcome")


class MitDirectoryChurchVerification(Document):
	def validate(self):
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


def copy_newest_verification(church: str | None, found_by: str | None = None) -> None:
	"""Put on *church* who last verified it and when, and the status they found. Each verification stays as
	the record of one visit or call, and the church shows the newest by date. The status may have been set by
	hand since, so it changes only when another verification is the newest now, or when the outcome of the
	newest is new (*found_by*). With none left it stays."""
	if not church:
		return
	found = frappe.get_all(
		VERIFICATION,
		filters={"church": church},
		fields=["name", "verified_on", "verified_by", "outcome"],
		order_by="verified_on desc, creation desc",
		limit=1,
	)
	newest = found[0] if found else frappe._dict()
	values = {"last_verified": newest.verified_on, "verified_by": newest.verified_by}
	shown = frappe.db.get_value(CHURCH, church, "last_verified")
	if newest.outcome and (newest.name == found_by or newest.verified_on != shown):
		values["status"] = "Closed" if newest.outcome == "Closed" else "Active"
	frappe.db.set_value(CHURCH, church, values)


def get_permission_query_conditions(user=None):
	"""A verification is as closed as its church, and open to the person who recorded it."""
	user = user or frappe.session.user
	churches = church_conditions(user)
	if not churches:
		return ""
	table = "`tabMit Directory Church Verification`"
	return (
		f"({table}.`owner` = {frappe.db.escape(user)} or {table}.`church` in "
		f"(select `name` from `tabMit Directory Church` where {churches}))"
	)


def has_permission(doc, ptype=None, user=None):
	"""The same rules as the list. A new verification is checked in validate, which names the reason."""
	user = user or frappe.session.user
	if doc.is_new() or doc.owner == user or has_full_directory_access(user):
		return True
	return is_member_of(user, doc.church)
