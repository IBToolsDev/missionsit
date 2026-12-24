# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Who sees which deputation records.

Deputation records belong to one missionary: their requests to churches, their travel, the
offerings they received, their notes of each conversation. A missionary sees and changes only
their own, and an Organization Admin those of their organizations' missionaries
(missionsit.missionary_scope). Each DocType's get_permission_query_conditions and has_permission
(registered in hooks.py) call these.
"""

import frappe

from missionsit.missionary_scope import (
	fill_own_missionary,
	has_own_permission,
	is_in_reach,
	own_conditions,
)


def own_missionary(user: str | None = None) -> str | None:
	"""The Missionary record of *user*, if they have one."""
	user = user or frappe.session.user
	if user == "Guest":
		return None
	return frappe.db.get_value("Mit Directory Missionaries", {"user": user}, "name")


def query_conditions(doctype: str, user: str | None = None) -> str:
	"""The list holds only the records of the missionaries in the user's reach."""
	return own_conditions(user, doctype)


def has_missionary_permission(doc, user: str | None = None, permission_type: str = "read") -> bool:
	"""The form opens the same records as the list. A new one, before its missionary is set, is theirs:
	set_own_missionary fills it in on save."""
	return has_own_permission(doc, permission_type, user)


def set_own_missionary(doc) -> None:
	"""Fill in the missionary on a record that a missionary saves, and keep them from saving one
	under the name of a missionary who is not in their reach."""
	own = own_missionary()
	if not own:
		fill_own_missionary(doc)
		return
	if not doc.get("missionary"):
		doc.missionary = own
	elif not is_in_reach(doc.missionary):
		frappe.throw(
			frappe._("You can only keep deputation records under your own name."), frappe.PermissionError
		)
