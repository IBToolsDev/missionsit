# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Who sees which deputation records.

Deputation records belong to one missionary: their requests to churches, their travel, the
offerings they received, their notes of each conversation. A missionary sees and changes only
their own; System Managers and Organization Admins see everyone's. Each DocType's
get_permission_query_conditions and has_permission (registered in hooks.py) call these.
"""

import frappe

ADMIN_ROLES = {"System Manager", "Organization Admin"}


def is_admin(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(ADMIN_ROLES & set(frappe.get_roles(user)))


def own_missionary(user: str | None = None) -> str | None:
	"""The Missionary record of *user*, if they have one."""
	user = user or frappe.session.user
	if user == "Guest":
		return None
	return frappe.db.get_value("Mit Directory Missionaries", {"user": user}, "name")


def query_conditions(doctype: str, user: str | None = None) -> str:
	"""A missionary's list holds only their own records."""
	user = user or frappe.session.user
	if is_admin(user) or "Missionary" not in frappe.get_roles(user):
		return ""
	missionary = own_missionary(user)
	if not missionary:
		return "1=0"
	return f"`tab{doctype}`.`missionary` = {frappe.db.escape(missionary)}"


def has_missionary_permission(doc, user: str | None = None, permission_type: str = "read") -> bool:
	"""A missionary may open and change only their own records. A new one, before its
	missionary is set, is theirs: set_own_missionary fills it in on save."""
	user = user or frappe.session.user
	if is_admin(user) or "Missionary" not in frappe.get_roles(user):
		return True
	if not doc.get("missionary"):
		return permission_type == "create" or bool(getattr(doc, "is_new", lambda: False)())
	return doc.get("missionary") == own_missionary(user)


def set_own_missionary(doc) -> None:
	"""Fill in the missionary on a record a missionary saves, and keep them from saving one
	under someone else's name."""
	if is_admin():
		if not doc.get("missionary"):
			doc.missionary = own_missionary()
		return
	missionary = own_missionary()
	if not missionary:
		return
	if doc.get("missionary") and doc.missionary != missionary:
		frappe.throw(
			frappe._("You can only keep deputation records under your own name."), frappe.PermissionError
		)
	doc.missionary = missionary
