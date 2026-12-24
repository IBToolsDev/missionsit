# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Whose records a user may work with: the missionaries in their reach.

- A Missionary: their own records only. Missionaries share only church profiles to work together: the Church
  Directory (with an approved Directory Access Request), Deputation Churches and the Church Map stay open to
  them. Contacts are never shared.
- An Organization Admin: the records of the missionaries whose Organization names them as its Admin User, and
  the records that name no missionary, such as a post from the web app that waits for review. One who is a
  missionary too also keeps their own.
- System Managers, and users with neither role, are not limited here.

missionaries_for is the one place with this rule. The list hooks, the form hooks and the other modules'
permission files all ask it, so a list and a form always agree. Flow follows it too, because Flow's tools
read with the person's own permissions. Frappe refuses when any has_permission hook returns a falsy value,
so a hook that does not apply returns True.
"""

import frappe
from frappe.utils import cstr

MISSIONARY = "Mit Directory Missionaries"
TRIP = "Mit Trips"
ORGANIZATION = "Mit Directory Organizations"
TEAM = "Mit Directory Missionary Team"
CHURCH = "Mit Directory Church"
# The churches that everyone may see. A closed church stays out, whatever its visibility.
PUBLIC_CHURCH = {"status": "Active", "visibility": "Public"}
ORGANIZATION_ADMIN = "Organization Admin"
# Who runs a site or an organization. An Organization Admin still reaches only their own missionaries.
ADMIN_ROLES = ("System Manager", ORGANIZATION_ADMIN)
READ_TYPES = (None, "read", "select", "print", "email", "export", "report")
WRITE_TYPES = ("write", "submit", "cancel", "delete")


def missionaries_for(user: str | None = None) -> set[str] | None:
	"""The missionaries whose records *user* may work with; None when nothing limits them."""
	return people_for(MISSIONARY, "Missionary", user)


def people_for(doctype: str, role: str, user: str | None = None) -> set[str] | None:
	"""The records of *doctype* (missionaries or tentmakers) in the reach of *user*: their own, and for an
	Organization Admin those of the organizations they administer. None when nothing limits them: a System
	Manager, or a user with neither *role* nor Organization Admin. It is one small query, read again each time,
	so a change of organization counts at once."""
	user = user or frappe.session.user
	roles = frappe.get_roles(user)
	if "System Manager" in roles or not {role, ORGANIZATION_ADMIN} & set(roles):
		return None
	person = frappe.qb.DocType(doctype)
	query = frappe.qb.from_(person).select(person.name)
	in_reach = person.user == user
	if ORGANIZATION_ADMIN in roles:
		organization = frappe.qb.DocType(ORGANIZATION)
		query = query.left_join(organization).on(organization.name == person.organization)
		in_reach = in_reach | (organization.admin_user == user)
	return set(query.where(in_reach).run(pluck=True))


def is_organization_admin(user: str | None = None) -> bool:
	"""Whether *user* is an Organization Admin and not a System Manager, whom nothing limits."""
	roles = frappe.get_roles(user or frappe.session.user)
	return ORGANIZATION_ADMIN in roles and "System Manager" not in roles


def admin_organizations(user: str) -> list[str] | None:
	"""The organizations *user* administers; None when they are not an Organization Admin."""
	if not is_organization_admin(user):
		return None
	return frappe.get_all(ORGANIZATION, filters={"admin_user": user}, pluck="name")


def missionary_for(user: str) -> str | None:
	"""The one Missionary record that *user* works under: "" when they have the role and no record yet, and
	None for an admin or a user without the role, who work under nobody's name."""
	roles = frappe.get_roles(user)
	if "Missionary" not in roles or any(role in roles for role in ADMIN_ROLES):
		return None
	return frappe.db.get_value(MISSIONARY, {"user": user}, "name") or ""


def is_in_reach(missionary: str | None, user: str | None = None) -> bool:
	"""Whether *user* may work with a saved record that names *missionary*, or names none."""
	missionaries = missionaries_for(user)
	if missionaries is None:
		return True
	return missionary in missionaries if missionary else is_organization_admin(user)


def reach_filters() -> dict:
	"""The filters that keep a list of missionaries to those in the reader's reach. Member Care reads every
	Missionary record, but not everything that is kept about each missionary."""
	missionaries = missionaries_for()
	return {} if missionaries is None else {"name": ["in", sorted(missionaries)]}


def reach_conditions(column: str, names: set[str] | list[str] | None, with_unnamed: bool = False) -> str:
	"""The SQL that keeps *column* to *names*, and *with_unnamed* also to the records that name nobody. No
	condition when *names* is None."""
	if names is None:
		return ""
	rules = [f"ifnull({column}, '') = ''"] if with_unnamed else []
	if names:
		rules.append(f"{column} in ({', '.join(map(frappe.db.escape, sorted(names)))})")
	return f"({' or '.join(rules)})" if rules else "1=0"


# --- Records with their own missionary ---------------------------------------------------------------


def own_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the records of the missionaries in the user's reach."""
	return reach_conditions(
		f"`tab{doctype}`.`missionary`", missionaries_for(user), with_unnamed=is_organization_admin(user)
	)


def has_own_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the record's missionary is in the user's reach. A new record before its missionary is
	set is theirs: fill_own_missionary fills it in on save."""
	if not doc.get("missionary") and is_new(doc, ptype):
		return True
	return is_in_reach(doc.get("missionary"), user)


def fill_own_missionary(doc, method=None) -> None:
	"""before_validate: a Missionary's new record is under their own name. has_permission refuses a
	record under another missionary's name. What they send in on the web app, they send as a visitor."""
	if doc.flags.from_web:
		return
	fill_own_name(doc, "missionary", missionary_for(frappe.session.user), ask_for_own_missionary())


def ask_for_own_missionary() -> str:
	"""What a Missionary who has no record yet has to do first."""
	return frappe._(
		"Create your own record under Missionaries in the Directory first. Every record you add is kept under it."
	)


def fill_own_name(doc, fieldname: str, own: str | None, ask: str) -> None:
	"""Put *own*, the record that the user works under, in the empty *fieldname* of *doc*. A user who has the
	role and no record yet could not open again what they add, so their new record waits, and *ask* tells them
	why. Code that saves with ignore_permissions, such as a public form, is not stopped."""
	if own is None or doc.get(fieldname):
		return
	if own:
		doc.set(fieldname, own)
	elif doc.is_new() and not doc.flags.ignore_permissions:
		frappe.throw(ask)


def check_contact_in_reach(
	missionary: str | None, supporter: str | None = None, user: str | None = None
) -> None:
	"""Refuse a supporter of another missionary, and, for a Missionary, a user other than themselves. A link
	field checks only that the record exists, and these records copy the person's email and mobile."""
	if supporter and frappe.db.get_value("Mit Contacts Supporter", supporter, "missionary") != missionary:
		frappe.throw(frappe._("{0} is not a supporter of this missionary.").format(supporter))
	if user and user != frappe.session.user and missionary_for(frappe.session.user) is not None:
		if not frappe.has_permission("User", "read", doc=user):
			frappe.throw(
				frappe._("You can choose only yourself as the user. Add other people as supporters.")
			)


def is_new(doc, ptype) -> bool:
	"""True for a create check, or for a record that is not saved yet."""
	return ptype == "create" or bool(getattr(doc, "is_new", lambda: False)())


# --- Member Care: reads the care records of every missionary ------------------------------------------

# Roles add up: what Member Care may do, another role of the same user does not take away.


def care_missionaries_for(user: str | None = None) -> set[str] | None:
	"""missionaries_for, for the records that the Member Care role reads: no limit for Member Care."""
	if "Member Care" in frappe.get_roles(user or frappe.session.user):
		return None
	return missionaries_for(user)


def care_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: own_conditions, and every record for Member Care."""
	if care_missionaries_for(user) is None:
		return ""
	return own_conditions(user, doctype)


def has_care_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission for a check-in, which Member Care reads and writes for every missionary."""
	return "Member Care" in frappe.get_roles(user) or has_own_permission(doc, ptype, user)


def has_household_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: Member Care reads every household, and changes only those in their own reach."""
	if ptype in READ_TYPES and "Member Care" in frappe.get_roles(user):
		return True
	return has_own_permission(doc, ptype, user)


# --- Health profiles: private to their missionary and Member Care --------------------------------------


def health_missionaries_for(user: str | None = None) -> set[str] | None:
	"""missionaries_for, for health profiles. The Organization Admin role reads none of them, so an
	Organization Admin who is a missionary too reads only their own."""
	missionaries = care_missionaries_for(user)
	if missionaries is None:
		return None
	return set(frappe.get_all(MISSIONARY, filters={"user": user or frappe.session.user}, pluck="name"))


def health_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the health profiles of the missionaries whose profiles the user reads."""
	return reach_conditions(f"`tab{doctype}`.`missionary`", health_missionaries_for(user))


def has_health_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the user reads the health profiles of the profile's missionary."""
	if not doc.get("missionary") and is_new(doc, ptype):
		return True
	missionaries = health_missionaries_for(user)
	return missionaries is None or doc.get("missionary") in missionaries


# --- Funds: own, or shared with every missionary ------------------------------------------------------


def fund_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the funds in the user's reach, and the shared funds that name no
	missionary, such as General Support."""
	return reach_conditions(f"`tab{doctype}`.`missionary`", missionaries_for(user), with_unnamed=True)


def has_fund_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a Missionary reads a shared fund, and reads and changes their own. A fund that a
	Missionary creates is their own (fill_own_missionary)."""
	if not doc.get("missionary") and ptype in READ_TYPES:
		return True
	return has_own_permission(doc, ptype, user)


# --- Records that belong to a missionary's trip ------------------------------------------------------


def trip_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the records of the trips in the user's reach."""
	trips = own_conditions(user, TRIP)
	return trips and f"`tab{doctype}`.`trip` in (select `name` from `tab{TRIP}` where {trips})"


def has_trip_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the record's trip is in the user's reach."""
	if missionaries_for(user) is None:
		return True
	trip = doc.get("trip")
	return bool(trip) and is_in_reach(frappe.db.get_value(TRIP, trip, "missionary"), user)


# --- Organizations: the one a missionary is affiliated with -------------------------------------------


def _own_organization(missionary: str) -> str | None:
	return missionary and frappe.db.get_value(MISSIONARY, missionary, "organization")


def organization_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the Organization that the user's Missionary record names."""
	missionary = missionary_for(user or frappe.session.user)
	if missionary is None:
		return ""
	organization = _own_organization(missionary)
	return reach_conditions(f"`tab{doctype}`.`name`", [organization] if organization else [])


def has_organization_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a Missionary reads and changes the Organization that an administrator set on their
	record. An Organization Admin reads every Organization, and changes those that name them as Admin User."""
	user = user or frappe.session.user
	if is_organization_admin(user):
		return ptype in READ_TYPES or doc.name in admin_organizations(user)
	missionary = missionary_for(user)
	if missionary is None:
		return True
	organization = _own_organization(missionary)
	return bool(organization) and doc.name == organization


# --- Files: with the record they are attached to -------------------------------------------------------


def file_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions for File: a private file of a record of this app is listed for whoever finds
	that record in its own list, and for the user who added the file. Frappe lists it by the role alone."""
	user = user or frappe.session.user
	if "System Manager" in frappe.get_roles(user):
		return ""
	attached = frappe.get_all("File", {"is_private": 1}, pluck="attached_to_doctype", distinct=True)
	limited = {name for name in attached if name in frappe.get_hooks("has_permission") and is_ours(name)}
	if not limited:
		return ""
	rules = [
		"`tabFile`.`is_private` = 0",
		f"`tabFile`.`owner` = {frappe.db.escape(user)}",
		"`tabFile`.`attached_to_doctype` is null",
		f"`tabFile`.`attached_to_doctype` not in ({', '.join(map(frappe.db.escape, sorted(limited)))})",
	]
	for name in sorted(limited):
		if frappe.has_permission(name, "read", user=user):
			records = frappe.qb.get_query(
				name, fields=["name"], ignore_permissions=False, user=user
			).get_sql()
			rules.append(
				f"(`tabFile`.`attached_to_doctype` = {frappe.db.escape(name)}"
				f" and `tabFile`.`attached_to_name` in ({records}))"
			)
	return " or ".join(rules)


# --- Every record stays where it is stored -------------------------------------------------------------


def is_ours(doctype: str) -> bool:
	"""Whether *doctype* is one of this app's, for the hooks that run for every doctype."""
	return doctype.startswith("Mit ")


def has_stored_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission for every doctype: a record stays with its missionary, trip, organization or church
	until somebody who may change it moves it. Frappe asks about the edited copy that is being saved, so when
	its owner or a link on it differs from the stored one, this asks about the stored record too. A stored
	record equals its own row, so the second question ends there."""
	# Without a ptype Frappe only lists what the form may offer, also for a copy that was just saved.
	if ptype in (None, "create") or not is_ours(doc.doctype) or doc.meta.issingle:
		return True
	if "System Manager" in frappe.get_roles(user):
		return True
	if ptype not in WRITE_TYPES:
		return has_sent_permission(doc, ptype, user)
	fields = ["owner", *(field.fieldname for field in doc.meta.get_link_fields() if not field.is_virtual)]
	stored = doc.name and frappe.db.get_value(doc.doctype, doc.name, fields, as_dict=True)
	if not stored:
		return True
	if not doc.is_new() and all((doc.get(field) or None) == (stored[field] or None) for field in fields):
		return True
	return frappe.has_permission(doc.doctype, ptype, doc=frappe.get_doc(doc.doctype, doc.name), user=user)


def has_sent_permission(doc, ptype: str, user=None) -> bool:
	"""A reader may also send a copy of a record, as the print view does, and the answer shows the titles of
	what the copy names. So the stored record must be open to them, and every record that the copy adds."""
	# Frappe leaves this flag on a document that it read from the database itself, and no request can set it.
	if "for_update" in doc.flags:
		return True
	stored = doc.name and frappe.db.exists(doc.doctype, doc.name)
	if stored and not frappe.has_permission(doc.doctype, ptype, doc=stored, user=user):
		return False
	return not get_closed_links(doc, frappe.get_doc(doc.doctype, stored) if stored else None, user)


def keep_row_on_its_record(doc, method=None, *args) -> None:
	"""before_validate, before_rename and before_discard for every doctype: a table row stays on its own record,
	whether it is sent on its own or in the table of a record. Frappe asks only about the record that the row
	names now."""
	if not is_ours(doc.doctype):
		return
	if doc.meta.istable:
		moved = _is_on_another_record(doc, doc.parenttype, doc.parent)
	elif doc.get_doc_before_save():
		sent = [row for row in doc.get_all_children() if row.name and not row.is_new()]
		added = [row for row in sent if not row.get_doc_before_save()]
		moved = any(_is_on_another_record(row, doc.doctype, doc.name) for row in added)
	else:
		return
	if moved:
		frappe.throw(frappe._("A row of a table stays on its own record."), frappe.PermissionError)


def _is_on_another_record(row, parenttype: str, parent: str) -> bool:
	stored = frappe.db.get_value(row.doctype, row.name, ["parenttype", "parent"])
	return bool(stored) and tuple(map(cstr, stored)) != (cstr(parenttype), cstr(parent))


def move_records_along(doc, method=None) -> None:
	"""on_update for every doctype: when a record goes to another missionary, the records that fetch their
	missionary from it follow at once, such as the incidents of a trip and the travel of a furlough. Their
	copy decides who reads them, and they are not saved now."""
	before = doc.get_doc_before_save()
	if not is_ours(doc.doctype) or not before or before.get("missionary") == doc.get("missionary"):
		return
	for doctype, link, source in get_fetched_missionaries():
		if source == doc.doctype:
			frappe.db.set_value(
				doctype, {link: doc.name}, "missionary", doc.missionary, update_modified=False
			)


def get_fetched_missionaries() -> list[tuple[str, str, str]]:
	"""The doctypes that take their missionary from another record: (doctype, link field, linked doctype). A
	missionary that is only suggested, as the trip's on an expense, does not follow."""
	fields = frappe.get_all(
		"DocField",
		filters={"fieldname": "missionary", "fetch_from": ["like", "%.missionary"], "fetch_if_empty": 0},
		fields=["parent", "fetch_from"],
	)
	links = [(field.parent, field.fetch_from.split(".")[0]) for field in fields]
	return [(doctype, link, frappe.get_meta(doctype).get_field(link).options) for doctype, link in links]


# --- A record links only to what its user may read ------------------------------------------------------


def check_links_in_reach(doc, method=None) -> None:
	"""before_validate for every doctype: refuse a new link to a record that the user may not read, on the
	record and in its tables. A link field checks only that the record exists, but a record copies or shows
	something of what it names, and some change it. The same holds for a ToDo or an Event about a record of
	this app. A link that was there before the save stays, so an older record still saves. System Managers, and
	code that saves with ignore_permissions, are not limited. The message names only what the user sent."""
	if doc.flags.ignore_permissions or "System Manager" in frappe.get_roles():
		return
	for doctype, names in get_closed_links(doc, doc.get_doc_before_save()).items():
		message = frappe._("You cannot open {0} {1}, so you cannot choose it here.").format(
			frappe._(doctype), ", ".join(sorted(names))
		)
		if doctype == CHURCH:
			message += " " + frappe._("Ask an administrator to set it.")
		frappe.throw(message, frappe.PermissionError)


def get_closed_links(doc, before=None, user: str | None = None) -> dict[str, set[str]]:
	"""The records, by doctype, that *doc* and its rows name, that *before* did not, and that *user* may not
	read."""
	found = _get_guarded_links(doc, user)
	known = _get_guarded_links(before, user) if found and before else {}
	closed = {}
	for doctype, names in found.items():
		if added := names - known.get(doctype, set()):
			closed[doctype] = added - _get_readable(doctype, added, user)
	return {doctype: names for doctype, names in closed.items() if names}


def _get_guarded_links(doc, user: str | None = None) -> dict[str, set[str]]:
	"""The records that *doc* and its rows name, by doctype, among those that a rule here closes to some. A
	record of another app names this app's records in its dynamic links."""
	found: dict[str, set[str]] = {}
	ours = is_ours(doc.doctype)
	for row in (doc, *doc.get_all_children()):
		for field in (*(row.meta.get_link_fields() if ours else ()), *row.meta.get_dynamic_link_fields()):
			value = row.get(field.fieldname)
			doctype = field.options if field.fieldtype == "Link" else row.get(field.options)
			if not value or not doctype or not (ours or is_ours(doctype)):
				continue
			if _is_guarded(doc, field, doctype, user):
				found.setdefault(doctype, set()).add(value)
	return found


def _is_guarded(doc, field, doctype: str, user: str | None = None) -> bool:
	"""Whether the *field* of *doc*, a link to *doctype*, may name only a record that the user may read."""
	if doctype == "Address":
		# A read-only address is filled in from the supporter whose address it is.
		return not field.read_only
	if doctype == MISSIONARY:
		# has_permission has checked whose record this is, and a team has its own rule for its members. A user
		# whom no reach limits, such as a church that lends a car, may name any missionary.
		is_checked = field.fieldname == "missionary" or doc.doctype == TEAM
		return not is_checked and missionaries_for(user) is not None
	# The ID of an Organization is its name, so a link to it shows nothing more.
	return is_ours(doctype) and doctype != ORGANIZATION and doctype in frappe.get_hooks("has_permission")


def _get_readable(doctype: str, names: set[str], user: str | None = None) -> set[str]:
	"""Those of *names* that the user finds in the list of *doctype*, as the search of a link field does, and
	the Active Public churches, which the web app shows to everyone."""
	if not frappe.has_permission(doctype, "read", user=user):
		return set()
	named = {"name": ["in", list(names)]}
	readable = set(frappe.get_list(doctype, filters=named, pluck="name", limit_page_length=0, user=user))
	if doctype == CHURCH:
		readable |= set(frappe.get_all(CHURCH, filters={**named, **PUBLIC_CHURCH}, pluck="name"))
	return readable
