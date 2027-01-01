# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Who reads and changes the Marketplace's records, beyond what each doctype's roles give.

Three kinds of record need more than a role:

- Shared records a missionary writes for others to read (needs, reviews, classifieds): every member reads
  them, but only the missionary they name changes them, or the staff who run the Marketplace
  (has_shared_permission).
- Requests: the missionary who asks reads their own, staff read those of their organization's missionaries,
  and whoever posted a listing, good or event, a missionary too, reads the requests for it, so they can answer
  them (request_conditions and has_request_permission).
- Listings: a member reads the Active listings and their own, so a post from the web app waiting for
  review stays with the staff until it is made Active (listing_conditions and has_listing_permission).

Records a provider posts (goods, events, volunteers) need no hook: their roles read every record and
change only their own ("Only If Creator"). Staff are the roles that missionsit.reach calls staff, here the
Organization Admin and the Marketplace Manager. Frappe refuses when any has_permission hook returns a falsy
value, so a hook that does not apply returns True.
"""

import frappe

from missionsit import reach

READ_TYPES = ("read", "select", "print", "report", "export", "email")


def has_shared_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: every member reads; the record's own missionary changes it, and so do staff."""
	user = user or frappe.session.user
	if (ptype or "read") in READ_TYPES or reach.is_staff(user, doc.doctype, ptype):
		return True
	return reach.has_permission(doc, ptype, user)


def request_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the requests the user reaches, and those they answer."""
	user = user or frappe.session.user
	asked = reach.conditions(user, doctype)
	return asked and f"({asked} or `tab{doctype}`.`provider_user` = {frappe.db.escape(user)})"


def has_request_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the missionary who asked and their staff, or whoever posted what is asked for."""
	user = user or frappe.session.user
	# A new request is only in the asker's own name, whatever provider it was sent with.
	posted = not reach.is_new(doc, ptype) and doc.get("provider_user") == user
	return posted or reach.has_permission(doc, ptype, user)


def listing_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: a member's own listings and the Active ones."""
	user = user or frappe.session.user
	if reach.is_staff(user, doctype):
		return ""
	return f"(`tab{doctype}`.`status` = 'Active' or `tab{doctype}`.`owner` = {frappe.db.escape(user)})"


def has_listing_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a member opens their own listings and the Active ones."""
	user = user or frappe.session.user
	if reach.is_staff(user, doc.doctype) or doc.get("status") == "Active" or doc.get("owner") == user:
		return True
	return doc.is_new()
