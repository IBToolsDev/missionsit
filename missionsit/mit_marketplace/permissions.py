# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Who reads and changes the Marketplace's records, beyond what each doctype's roles give.

Two kinds of record need more than a role:

- Shared records a missionary writes for others to read (needs, reviews, classifieds): every member reads
  them, but only the missionary they name changes them (has_shared_permission).
- Requests: the missionary who asks reads their own, and whoever posted the listing, good or event (a
  missionary, church or agency) reads the requests for it, so they can answer them (request_conditions and
  has_request_permission).

- Listings: a member reads the Active listings and their own, so a post from the web app waiting for
  review stays with the admins until it is made Active (listing_conditions and has_listing_permission).

Records a provider posts (goods, events, volunteers) need no hook: their roles read every record and
change only their own ("Only If Creator"). An Organization Admin reads every listing and every shared
record, and otherwise works with the missionaries in their reach (missionsit.missionary_scope). System
Managers are not limited here. Frappe refuses when any has_permission hook returns a falsy value, so a hook
that does not apply returns True.
"""

import frappe
from frappe.model import no_value_fields

from missionsit.missionary_scope import (
	ADMIN_ROLES,
	has_own_permission,
	is_organization_admin,
	missionaries_for,
	own_conditions,
)

PROVIDER_ROLES = ("Missions Church User", "Agency User")
READ_TYPES = ("read", "select", "print", "report", "export", "email")


def has_shared_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: every member reads; only the record's own missionary changes it."""
	if (ptype or "read") in READ_TYPES:
		return True
	return has_own_permission(doc, ptype, user)


def provider_for(user: str) -> bool:
	"""True when *user* answers requests as a provider, and is neither an admin nor a missionary."""
	roles = frappe.get_roles(user)
	return (
		any(role in roles for role in PROVIDER_ROLES)
		and "Missionary" not in roles
		and not any(role in roles for role in ADMIN_ROLES)
	)


def request_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: a missionary's own requests, and the requests for what the user posted."""
	user = user or frappe.session.user
	posted = f"`tab{doctype}`.`provider_user` = {frappe.db.escape(user)}"
	if provider_for(user):
		return posted
	own = own_conditions(user, doctype)
	return own and f"({own} or {posted})"


def has_request_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the missionary who asked, or the user who posted what is asked for."""
	user = user or frappe.session.user
	# A new record's provider user is what the client sent; only a stored one was taken from the post.
	if ptype not in ("create", "delete") and not doc.is_new() and doc.get("provider_user") == user:
		return True
	if provider_for(user):
		return False
	return has_own_permission(doc, ptype, user)


def is_record_missionary(doc, user: str | None = None) -> bool:
	"""Whether *doc* names a missionary whom *user* is or administers. False for a church or agency account,
	which no reach limits."""
	reach = missionaries_for(user)
	return reach is not None and doc.missionary in reach


def is_admin_of(doc, user: str | None = None) -> bool:
	"""Whether *user* is a System Manager, or the Organization Admin of *doc*'s missionary."""
	user = user or frappe.session.user
	return "System Manager" in frappe.get_roles(user) or (
		is_organization_admin(user) and is_record_missionary(doc, user)
	)


def has_changes_beyond(doc, *editable: str) -> bool:
	"""Whether the saved *doc* gets a new value in a field other than *editable*."""
	before = doc.get_doc_before_save()
	return any(
		doc.has_value_changed(field.fieldname) and (doc.get(field.fieldname) or before.get(field.fieldname))
		for field in doc.meta.fields
		if field.fieldtype not in no_value_fields and field.fieldname not in editable
	)


def is_member_only(user: str) -> bool:
	"""True when *user* reads the Marketplace as a member, not as an admin."""
	roles = frappe.get_roles(user)
	return not any(role in roles for role in ADMIN_ROLES)


def listing_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: a member's own listings and the Active ones."""
	user = user or frappe.session.user
	if not is_member_only(user):
		return ""
	return f"(`tab{doctype}`.`status` = 'Active' or `tab{doctype}`.`owner` = {frappe.db.escape(user)})"


def has_listing_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a member opens their own listings and the Active ones."""
	user = user or frappe.session.user
	if not is_member_only(user) or doc.get("status") == "Active" or doc.get("owner") == user:
		return True
	return doc.is_new()
