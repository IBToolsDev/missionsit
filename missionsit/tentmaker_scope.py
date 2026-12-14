# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""A Tentmaker reads only their own Tentmaker record and the jobs and skills under it.

A tentmaker works a trade abroad and keeps their own record in the Directory, as a missionary does. The
Tentmaker role follows the rule of missionsit.missionary_scope: System Managers see every tentmaker, and
users without the Tentmaker role are not limited here. An Organization Admin sees the Tentmaker records of
the organizations they administer, and reads every tentmaker's jobs and skills, as they read every
missionary's records in the Missionary module. Frappe refuses when any has_permission hook returns a falsy value,
so a hook that does not apply returns True.
"""

import frappe

from missionsit.missionary_scope import UNLIMITED_ROLES, is_new

TENTMAKER = "Mit Directory Tentmakers"
ORGANIZATION = "Mit Directory Organizations"
ROLE = "Tentmaker"


def tentmaker_for(user: str) -> str | None:
	"""The Tentmaker record of *user*, when the scope applies to them; None when it does not."""
	roles = frappe.get_roles(user)
	if ROLE not in roles or any(role in roles for role in UNLIMITED_ROLES):
		return None
	return frappe.db.get_value(TENTMAKER, {"user": user}, "name") or ""


def _admin_organizations(user: str) -> list[str] | None:
	"""The organizations *user* administers, or None when they are not a plain Organization Admin."""
	roles = frappe.get_roles(user)
	if "Organization Admin" not in roles or "System Manager" in roles:
		return None
	return frappe.get_all(ORGANIZATION, filters={"admin_user": user}, pluck="name")


# --- The Tentmaker record ----------------------------------------------------------------------------


def record_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: a Tentmaker's own record, or an Organization Admin's tentmakers."""
	user = user or frappe.session.user
	organizations = _admin_organizations(user)
	if organizations is not None:
		if not organizations:
			return "1=0"
		return f"`tab{TENTMAKER}`.`organization` in ({', '.join(map(frappe.db.escape, organizations))})"
	tentmaker = tentmaker_for(user)
	if tentmaker is None:
		return ""
	if not tentmaker:
		return "1=0"
	return f"`tab{TENTMAKER}`.`name` = {frappe.db.escape(tentmaker)}"


def has_record_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a Tentmaker opens only their own record, and creates one only when they have none."""
	user = user or frappe.session.user
	organizations = _admin_organizations(user)
	if organizations is not None:
		return doc.get("organization") in organizations or (
			is_new(doc, ptype) and not doc.get("organization")
		)
	tentmaker = tentmaker_for(user)
	if tentmaker is None:
		return True
	if is_new(doc, ptype):
		return not tentmaker
	return bool(tentmaker) and doc.name == tentmaker


# --- Records with their own tentmaker ----------------------------------------------------------------


def own_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the records whose tentmaker is the user's."""
	tentmaker = tentmaker_for(user or frappe.session.user)
	if tentmaker is None:
		return ""
	if not tentmaker:
		return "1=0"
	return f"`tab{doctype}`.`tentmaker` = {frappe.db.escape(tentmaker)}"


def has_own_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the record's tentmaker is the user's. A new record before its tentmaker is set is
	theirs: fill_own_tentmaker fills it in on save."""
	tentmaker = tentmaker_for(user or frappe.session.user)
	if tentmaker is None:
		return True
	if not doc.get("tentmaker"):
		return is_new(doc, ptype)
	return bool(tentmaker) and doc.tentmaker == tentmaker


def fill_own_tentmaker(doc, method=None) -> None:
	"""before_validate: a Tentmaker's new record is under their own name."""
	tentmaker = tentmaker_for(frappe.session.user)
	if tentmaker and not doc.get("tentmaker"):
		doc.tentmaker = tentmaker
