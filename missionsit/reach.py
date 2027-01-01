# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Who reaches which record. The roles of a DocType say what a person may do there; this module says with whose
records they may do it.

- A System Manager reaches every record.
- A Missionary reaches the records of their own missionary, and a Tentmaker those of their own tentmaker.
- A Trip Leader reaches the trips that name them under Leaders, and what belongs to those trips.
- Staff, which is everyone else (Organization Admin, Finance Manager, Directory Manager, Marketplace Manager,
  Web Manager, Member Care, and any role that a site adds), reach the missionaries, tentmakers and trips of
  the organizations that name them as the Admin User or under Staff. Staff of no organization reach none.

Each role counts only for what it gives on the DocType. So someone who is a Missionary and an Organization
Admin reads their own supporters and no others, as an Organization Admin has no right to supporters.

Records that belong to nobody (churches, camps, pages, periods) are shared, and their roles alone decide.
The rule works in the desk, the portal and Flow alike. Frappe refuses when any has_permission hook returns a
falsy value.
"""

import frappe
from frappe import _

MISSIONARY = "Mit Directory Missionaries"
TENTMAKER = "Mit Directory Tentmakers"
ORGANIZATION = "Mit Directory Organizations"
TRIP = "Mit Trips"
SUPPORTER = "Mit Contacts Supporter"
FUND = "Mit Stewardship Fund"
# The roles that reach records by who the person is, not by the organization they serve.
PERSONAL_ROLES = {
	"Missionary",
	"Tentmaker",
	"Trip Leader",
	"Church User",
	"Agency User",
	"All",
	"Guest",
	"Desk User",
}
# A record of these that names no missionary belongs to the whole site, such as a visitor's message to the
# office, so the staff of any organization handle it. Every missionary reads the shared funds.
SITE_WIDE_WHEN_BLANK = {
	FUND,
	"Mit Configs Help Request",
	"Mit Prayer Request",
	"Mit Web App Campaign",
	"Mit Web App Campaign Match",
	"Mit Web App Campaign Update",
	"Mit Web App Contact Message",
	"Mit Web App Fundraiser",
	"Mit Web App Short Link",
}
CHANGES = {"write": "write", "submit": "write", "cancel": "write", "amend": "write"}


# --- Who the user is -----------------------------------------------------------------------------------


def is_unlimited(user: str) -> bool:
	"""Whether *user* reaches every record."""
	return user == "Administrator" or "System Manager" in frappe.get_roles(user)


def get_organizations(user: str) -> list[str]:
	"""The organizations that name *user* as their Admin User or under Staff."""
	named = frappe.get_all(
		"Mit Directory Organization Staff", {"user": user, "parenttype": ORGANIZATION}, pluck="parent"
	)
	return sorted({*named, *frappe.get_all(ORGANIZATION, {"admin_user": user}, pluck="name")})


def get_roles_for(user: str, doctype: str, ptype: str | None = "read") -> list:
	"""The permission rows that give *user* the right to *ptype* on *doctype*."""
	action = ptype if ptype in ("create", "delete") else CHANGES.get(ptype, "read")
	roles = set(frappe.get_roles(user))
	return [
		row
		for row in frappe.get_meta(doctype).permissions
		if not row.permlevel and row.get(action) and row.role in roles
	]


def is_staff(user: str, doctype: str, ptype: str | None = "read") -> bool:
	"""Whether a staff role lets *user* do *ptype* on *doctype*. For shared records, which staff look after
	whatever their organization."""
	return is_unlimited(user) or any(
		row.role not in PERSONAL_ROLES for row in get_roles_for(user, doctype, ptype)
	)


def get_staff(missionary: str | None, roles: tuple[str, ...]) -> set[str]:
	"""The users with one of *roles* who serve the organization of *missionary*."""
	organization = missionary and frappe.db.get_value(MISSIONARY, missionary, "organization")
	if not organization:
		return set()
	users = {
		frappe.db.get_value(ORGANIZATION, organization, "admin_user"),
		*frappe.get_all(
			"Mit Directory Organization Staff",
			{"parent": organization, "parenttype": ORGANIZATION},
			pluck="user",
		),
	}
	return {user for user in users if user and set(roles) & set(frappe.get_roles(user))}


def get_reach(user: str, doctype: str, ptype: str | None = "read"):
	"""What *user* reaches when they do *ptype* on *doctype*: their own `missionary` and `tentmaker`, the
	`organizations` they serve, whether they come as a trip leader (`leads`), and whether a role gives them
	the records they made (`made`)."""
	rows = get_roles_for(user, doctype, ptype)
	roles = {row.role for row in rows}
	return frappe._dict(
		user=user,
		missionary="Missionary" in roles and frappe.db.get_value(MISSIONARY, {"user": user}, "name"),
		tentmaker="Tentmaker" in roles and frappe.db.get_value(TENTMAKER, {"user": user}, "name"),
		organizations=get_organizations(user)
		if any(row.role not in PERSONAL_ROLES and not row.if_owner for row in rows)
		else [],
		leads="Trip Leader" in roles and (doctype == TRIP or frappe.get_meta(doctype).has_field("trip")),
		made=any(row.if_owner and row.role != "Missionary" for row in rows),
		roles=roles,
	)


# --- Whose a record is ---------------------------------------------------------------------------------


def get_owner_field(doctype: str) -> str | None:
	"""The field that says whose a record of *doctype* is: its trip, tentmaker or missionary."""
	meta = frappe.get_meta(doctype)
	fields = ("trip",) if meta.module == "Mit Trips" else ("tentmaker", "missionary")
	return next((field for field in fields if meta.has_field(field)), None)


def _quote(names) -> str:
	return ", ".join(frappe.db.escape(name) for name in names)


def _people_rules(column: str, people: str, own: str | None, organizations: list[str]) -> list[str]:
	"""Rules for a *column* that names one of *people*: the user's *own*, or one of their *organizations*."""
	rules = [f"{column} = {frappe.db.escape(own)}"] if own else []
	if organizations:
		rules.append(
			f"{column} in (select `name` from `tab{people}` where `organization` in ({_quote(organizations)}))"
		)
	return rules


def _trip_rules(reach) -> list[str]:
	"""Rules for the rows of Trips."""
	table = f"`tab{TRIP}`"
	rules = _people_rules(f"{table}.`missionary`", MISSIONARY, reach.missionary, reach.organizations)
	if reach.organizations:
		rules.append(f"{table}.`organization` in ({_quote(reach.organizations)})")
	if reach.leads:
		rules.append(f"{table}.`name` in ({_led_trips(reach.user)})")
	return rules


def _led_trips(user: str) -> str:
	return (
		f"select `parent` from `tabMit Trips Leader` where `parenttype` = '{TRIP}' "
		f"and `user` = {frappe.db.escape(user)}"
	)


def _own_organization(reach) -> set[str]:
	"""The organizations that the user's own records name."""
	return {
		organization
		for doctype, name in ((MISSIONARY, reach.missionary), (TENTMAKER, reach.tentmaker))
		if name and (organization := frappe.db.get_value(doctype, name, "organization"))
	}


# --- The hooks -----------------------------------------------------------------------------------------


def conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the records of *doctype* that *user* reaches."""
	user = user or frappe.session.user
	if is_unlimited(user):
		return ""
	rules = _get_rules(get_reach(user, doctype), doctype)
	return f"({' or '.join(rules)})" if rules else "1=0"


def _get_rules(reach, doctype: str) -> list[str]:
	table = f"`tab{doctype}`"
	if doctype == TRIP:
		return _trip_rules(reach)
	if doctype == ORGANIZATION:
		names = {*get_organizations(reach.user), *_own_organization(reach)}
		return [f"{table}.`name` in ({_quote(sorted(names))})"] if names else []
	if doctype in (MISSIONARY, TENTMAKER):
		own = reach.missionary if doctype == MISSIONARY else reach.tentmaker
		return _people_rules(f"{table}.`name`", doctype, own, reach.organizations)

	field = get_owner_field(doctype)
	column = f"{table}.`{field}`"
	if field == "trip":
		trips = _trip_rules(reach)
		return [f"{column} in (select `name` from `tab{TRIP}` where {' or '.join(trips)})"] if trips else []
	people = TENTMAKER if field == "tentmaker" else MISSIONARY
	rules = _people_rules(column, people, reach[field], reach.organizations)
	owner = f"{table}.`owner` = {frappe.db.escape(reach.user)}"
	if reach.made:
		rules.append(owner)
	if reach.leads:
		# What a trip costs, in Stewardship.
		rules.append(f"{table}.`trip` in ({_led_trips(reach.user)})")
		rules.append(f"(ifnull({table}.`trip`, '') = '' and {owner})")
	if _reads_site_wide(reach, doctype):
		rules.append(f"ifnull({column}, '') = ''")
	return rules


def _reads_site_wide(reach, doctype: str, ptype: str | None = "read") -> bool:
	"""Whether the user reaches the records of *doctype* that name no missionary."""
	if doctype not in SITE_WIDE_WHEN_BLANK:
		return False
	is_read = ptype not in ("create", "delete") and ptype not in CHANGES
	return bool(reach.organizations) or (doctype == FUND and is_read and "Missionary" in reach.roles)


def has_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the same rule as the list. A new record that does not say whose it is yet passes:
	saving fills that in, and keep_in_reach looks again."""
	user = user or frappe.session.user
	if is_unlimited(user):
		return True
	new = is_new(doc, ptype)
	reach = get_reach(user, doc.doctype, "create" if new else ptype)
	if new and doc.doctype in (MISSIONARY, TENTMAKER):
		own = reach.missionary if doc.doctype == MISSIONARY else reach.tentmaker
		personal = reach.roles & {"Missionary", "Tentmaker"}
		return doc.get("organization") in reach.organizations or (bool(personal) and not own)
	if new and doc.doctype in (ORGANIZATION, TRIP):
		return (
			doc.doctype == ORGANIZATION or not doc.get("missionary") or reach.leads or _has_trip(doc, reach)
		)
	if new and not doc.get(get_owner_field(doc.doctype)):
		return True
	return _is_in_reach(doc, reach, ptype)


def _is_in_reach(doc, reach, ptype: str | None) -> bool:
	if doc.doctype == TRIP:
		return _has_trip(doc, reach)
	if doc.doctype == ORGANIZATION:
		return doc.name in get_organizations(reach.user) or doc.name in _own_organization(reach)
	if doc.doctype in (MISSIONARY, TENTMAKER):
		own = reach.missionary if doc.doctype == MISSIONARY else reach.tentmaker
		return (bool(own) and doc.name == own) or doc.get("organization") in reach.organizations

	field = get_owner_field(doc.doctype)
	named = doc.get(field)
	if field == "trip":
		return bool(named) and _has_trip(_get_trip(named), reach)
	if named and (
		named == reach[field]
		or _serves(TENTMAKER if field == "tentmaker" else MISSIONARY, named, reach.organizations)
	):
		return True
	is_theirs = doc.is_new() or doc.get("owner") == reach.user
	if reach.made and is_theirs:
		return True
	if reach.leads and (_leads(reach.user, doc.trip) if doc.get("trip") else is_theirs):
		return True
	return not named and _reads_site_wide(reach, doc.doctype, ptype)


def _serves(doctype: str, name: str, organizations: list[str]) -> bool:
	"""Whether the person *name* belongs to one of *organizations*."""
	return bool(organizations) and frappe.db.get_value(doctype, name, "organization") in organizations


def _get_trip(name: str):
	return (
		frappe.db.get_value(TRIP, name, ["name", "missionary", "organization"], as_dict=True)
		or frappe._dict()
	)


def _has_trip(trip, reach) -> bool:
	"""Whether the user reaches *trip*, as it is now: its missionary, its organization or its leaders."""
	missionary = trip.get("missionary")
	return (
		(bool(missionary) and missionary == reach.missionary)
		or trip.get("organization") in reach.organizations
		or (bool(missionary) and _serves(MISSIONARY, missionary, reach.organizations))
		or (reach.leads and _leads(reach.user, trip))
	)


def _leads(user: str, trip) -> bool:
	"""Whether *user* is one of the leaders of *trip*, a name or a record. For a saved trip its stored leaders
	count, as nobody may make themselves a leader in the copy that they send."""
	if not trip:
		return False
	if not isinstance(trip, str):
		if getattr(trip, "is_new", None) and trip.is_new():
			return any(row.user == user for row in trip.get("leaders") or [])
		trip = trip.get("name")
	return bool(frappe.db.exists("Mit Trips Leader", {"parent": trip, "parenttype": TRIP, "user": user}))


def is_new(doc, ptype) -> bool:
	"""True for a create check, or for a record that is not saved yet."""
	return ptype == "create" or bool(getattr(doc, "is_new", lambda: False)())


def is_scoped(doctype: str) -> bool:
	"""Whether this module decides who reaches the records of *doctype*."""
	hook = f"{__name__}.has_permission"
	return doctype.startswith("Mit ") and hook in frappe.get_hooks("has_permission").get(doctype, [])


def keep_in_reach(doc, method=None) -> None:
	"""validate for every doctype: what a person saves stays within their reach once its links are filled in.
	Frappe asks before that, when a new record may not say yet whose it is."""
	user = frappe.session.user
	if doc.flags.ignore_permissions or not is_scoped(doc.doctype) or is_unlimited(user):
		return
	ptype = "create" if doc.is_new() else "write"
	reach = get_reach(user, doc.doctype, ptype)
	if doc.is_new() and doc.doctype in (MISSIONARY, TENTMAKER, ORGANIZATION):
		return
	if not _is_in_reach(doc, reach, ptype):
		frappe.throw(
			_(
				"This record is for someone you do not serve. Choose one of your own, or ask a System Manager."
			),
			frappe.PermissionError,
		)
	_check_supporters(doc)


def _check_supporters(doc) -> None:
	"""Refuse a newly chosen supporter of another missionary whom the user may not read. A link field checks only
	that the record exists, and these records show the supporter's name."""
	before = doc.get_doc_before_save()
	for field in doc.meta.get("fields", {"fieldtype": "Link", "options": SUPPORTER}):
		name = doc.get(field.fieldname)
		if not name or (before and before.get(field.fieldname) == name):
			continue
		theirs = frappe.db.get_value(SUPPORTER, name, "missionary") == doc.get("missionary")
		if not theirs and not frappe.has_permission(SUPPORTER, "read", doc=name):
			frappe.throw(_("{0} is not a supporter of this missionary.").format(name), frappe.PermissionError)
