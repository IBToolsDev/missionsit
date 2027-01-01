# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Who reads and changes the Marketplace's records, beyond what each doctype's roles give.

Two kinds of record need more than a role:

- Shared records a missionary writes for others to read (needs, reviews, classifieds): every member reads
  them, but only the missionary they name changes them (has_shared_permission).
- Requests: the missionary who asks reads their own, and whoever posted a listing, good or event, a
  missionary too, reads the requests for it, so they can answer them (request_conditions and
  has_request_permission).

- Listings: a member reads the Active listings and their own, so a post from the web app waiting for
  review stays with the admins until it is made Active (listing_conditions and has_listing_permission).

Records a provider posts (goods, events, volunteers) need no hook: their roles read every record and
change only their own ("Only If Creator"). System Managers and Organization Admins are not limited here.
Frappe refuses when any has_permission hook returns a falsy value, so a hook that does not apply returns
True.
"""

import frappe

from missionsit.missionary_scope import UNLIMITED_ROLES, has_own_permission, is_new, missionary_for

PROVIDER_ROLES = ("Church User", "Agency User")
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
		and not any(role in roles for role in UNLIMITED_ROLES)
	)


def request_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: a missionary's own requests, and the requests a provider answers."""
	user = user or frappe.session.user
	missionary = missionary_for(user)
	if missionary is not None:
		posted = f"`tab{doctype}`.`provider_user` = {frappe.db.escape(user)}"
		if not missionary:
			return posted
		return f"(`tab{doctype}`.`missionary` = {frappe.db.escape(missionary)} or {posted})"
	if provider_for(user):
		return f"`tab{doctype}`.`provider_user` = {frappe.db.escape(user)}"
	return ""


def has_request_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the missionary who asked, or the provider who posted what is asked for."""
	user = user or frappe.session.user
	if missionary_for(user) is not None:
		# A new request is only in their own name, whatever provider it was sent with.
		posted = not is_new(doc, ptype) and doc.get("provider_user") == user
		return posted or has_own_permission(doc, ptype, user)
	if provider_for(user):
		return doc.get("provider_user") == user
	return True


def is_member_only(user: str) -> bool:
	"""True when *user* reads the Marketplace as a member, not as an admin."""
	roles = frappe.get_roles(user)
	return not any(role in roles for role in UNLIMITED_ROLES)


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
