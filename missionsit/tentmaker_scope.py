# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""A Tentmaker reads only their own Tentmaker record and the jobs and skills under it.

A tentmaker works a trade abroad and keeps their own record in the Directory, as a missionary does. The
rule is that of missionsit.missionary_scope: an Organization Admin reaches the tentmakers of the
organizations they administer, with their jobs and skills, and System Managers and users with neither role
are not limited here. Frappe refuses when any has_permission hook returns a falsy value, so a hook that does
not apply returns True.
"""

import frappe

from missionsit.missionary_scope import (
	ADMIN_ROLES,
	fill_own_name,
	is_new,
	is_organization_admin,
	people_for,
	reach_conditions,
)

TENTMAKER = "Mit Directory Tentmakers"
ROLE = "Tentmaker"


def tentmakers_for(user: str | None = None) -> set[str] | None:
	"""The tentmakers whose records *user* may work with; None when nothing limits them."""
	return people_for(TENTMAKER, ROLE, user)


def tentmaker_for(user: str) -> str | None:
	"""The one Tentmaker record that *user* works under: "" when they have the role and no record yet, and
	None for an admin or a user without the role."""
	roles = frappe.get_roles(user)
	if ROLE not in roles or any(role in roles for role in ADMIN_ROLES):
		return None
	return frappe.db.get_value(TENTMAKER, {"user": user}, "name") or ""


# --- The Tentmaker record ----------------------------------------------------------------------------


def record_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: a Tentmaker's own record, or an Organization Admin's tentmakers."""
	return reach_conditions(f"`tab{TENTMAKER}`.`name`", tentmakers_for(user))


def has_record_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a Tentmaker opens only their own record, and creates one only when they have none."""
	tentmakers = tentmakers_for(user)
	if tentmakers is None:
		return True
	if is_new(doc, ptype):
		return is_organization_admin(user) or not tentmakers
	return doc.name in tentmakers


# --- Records with their own tentmaker ----------------------------------------------------------------


def own_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the records of the tentmakers in the user's reach."""
	return reach_conditions(
		f"`tab{doctype}`.`tentmaker`", tentmakers_for(user), with_unnamed=is_organization_admin(user)
	)


def has_own_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the record's tentmaker is in the user's reach. A new record before its tentmaker is
	set is theirs: fill_own_tentmaker fills it in on save."""
	tentmakers = tentmakers_for(user)
	if tentmakers is None:
		return True
	if not doc.get("tentmaker"):
		return is_new(doc, ptype) or is_organization_admin(user)
	return doc.tentmaker in tentmakers


def fill_own_tentmaker(doc, method=None) -> None:
	"""before_validate: a Tentmaker's new record is under their own name."""
	fill_own_name(doc, "tentmaker", tentmaker_for(frappe.session.user), ask_for_own_tentmaker())


def ask_for_own_tentmaker() -> str:
	"""What a Tentmaker who has no record yet has to do first."""
	return frappe._(
		"Create your own record under Tentmakers in the Directory first. Every record you add is kept under it."
	)
