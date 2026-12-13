# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""A Missionary reads only their own records of the doctypes here.

Missionaries share only church profiles to work together: the Church Directory (with an approved
Directory Access Request), Deputation Churches and the Church Map stay open to them. Contacts are never
shared: a missionary reads only their own, and only the Organization that their Missionary record names.
The rule works in the desk and in Flow alike, because Flow's tools read with the person's own permissions.
It follows missionsit.mit_deputation.permissions, which keeps deputation records the same way.

System Managers, Organization Admins and users without the Missionary role are not limited here. Frappe
refuses when any has_permission hook returns a falsy value, so a hook that does not apply returns True.
"""

import frappe

MISSIONARY = "Mit Contacts Missionaries"
SUPPORTER = "Mit Contacts Supporter"
TRIP = "Mit Trips"
ORGANIZATION = "Mit Deputation Organization"
UNLIMITED_ROLES = ("System Manager", "Organization Admin")


def missionary_for(user: str) -> str | None:
	"""The Missionary record of *user*, when the scope applies to them; None when it does not."""
	roles = frappe.get_roles(user)
	if "Missionary" not in roles or any(role in roles for role in UNLIMITED_ROLES):
		return None
	return frappe.db.get_value(MISSIONARY, {"user": user}, "name") or ""


# --- Records with their own missionary ---------------------------------------------------------------


def own_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the records whose missionary is the user's."""
	missionary = missionary_for(user or frappe.session.user)
	if missionary is None:
		return ""
	if not missionary:
		return "1=0"
	return f"`tab{doctype}`.`missionary` = {frappe.db.escape(missionary)}"


def has_own_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the record's missionary is the user's. A new record before its missionary is set
	is theirs: fill_own_missionary fills it in on save."""
	missionary = missionary_for(user or frappe.session.user)
	if missionary is None:
		return True
	if not doc.get("missionary"):
		return is_new(doc, ptype)
	return bool(missionary) and doc.missionary == missionary


def fill_own_missionary(doc, method=None) -> None:
	"""before_validate: a Missionary's new record is under their own name. has_permission refuses a
	record under another missionary's name."""
	missionary = missionary_for(frappe.session.user)
	if missionary and not doc.get("missionary"):
		doc.missionary = missionary


def is_new(doc, ptype) -> bool:
	"""True for a create check, or for a record that is not saved yet."""
	return ptype == "create" or bool(getattr(doc, "is_new", lambda: False)())


# --- Funds: own, or shared with every missionary ------------------------------------------------------


def fund_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the user's funds, and the shared funds that name no missionary, such
	as General Support."""
	missionary = missionary_for(user or frappe.session.user)
	if missionary is None:
		return ""
	shared = f"ifnull(`tab{doctype}`.`missionary`, '') = ''"
	if not missionary:
		return shared
	return f"({shared} or `tab{doctype}`.`missionary` = {frappe.db.escape(missionary)})"


def has_fund_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a Missionary reads a shared fund, and reads and changes their own. A fund that a
	Missionary creates is their own (fill_own_missionary)."""
	missionary = missionary_for(user or frappe.session.user)
	if missionary is None:
		return True
	if not doc.get("missionary"):
		return is_new(doc, ptype) or ptype in (None, "read", "select", "print", "email", "export", "report")
	return bool(missionary) and doc.missionary == missionary


# --- Records that belong to a missionary's trip or supporter ------------------------------------------


def _through_conditions(user, doctype, field, parent) -> str:
	missionary = missionary_for(user or frappe.session.user)
	if missionary is None:
		return ""
	if not missionary:
		return "1=0"
	return (
		f"`tab{doctype}`.`{field}` in (select `name` from `tab{parent}` "
		f"where `missionary` = {frappe.db.escape(missionary)})"
	)


def _has_through_permission(doc, user, field, parent) -> bool:
	missionary = missionary_for(user or frappe.session.user)
	if missionary is None:
		return True
	linked = doc.get(field)
	return bool(missionary and linked) and frappe.db.get_value(parent, linked, "missionary") == missionary


def trip_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the records of the user's own trips."""
	return _through_conditions(user, doctype, "trip", TRIP)


def has_trip_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the record's trip is the user's."""
	return _has_through_permission(doc, user, "trip", TRIP)


def supporter_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the records of the user's own supporters."""
	return _through_conditions(user, doctype, "supporter", SUPPORTER)


def has_supporter_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the record's supporter is the user's."""
	return _has_through_permission(doc, user, "supporter", SUPPORTER)


# --- Organizations: the one a missionary is affiliated with -------------------------------------------


def _own_organization(missionary: str) -> str | None:
	return missionary and frappe.db.get_value(MISSIONARY, missionary, "organization")


def organization_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the Organization that the user's Missionary record names."""
	missionary = missionary_for(user or frappe.session.user)
	if missionary is None:
		return ""
	organization = _own_organization(missionary)
	if not organization:
		return "1=0"
	return f"`tab{doctype}`.`name` = {frappe.db.escape(organization)}"


def has_organization_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a Missionary reads and changes their own Organization, and may create one to link
	to their Missionary record."""
	missionary = missionary_for(user or frappe.session.user)
	if missionary is None or ptype == "create":
		return True
	organization = _own_organization(missionary)
	return bool(organization) and doc.name == organization
