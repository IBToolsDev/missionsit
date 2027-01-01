# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""All Contacts: one row in Mit Contacts All for every contact of every kind, kept in step with it.

Each kind of contact keeps its own records. Saving a contact writes its row in Mit Contacts All, and
deleting it removes the row, so one list shows every contact a missionary has. A new contact made from
that list creates the real record of the chosen kind first, as the user, and then its row. A row is set
only once: the contact's own record is the one to change, and the sync writes the row past that rule.

A user reads a row only when they may read its kind of contact, and a Missionary only their own rows,
so the list never shows more than the contact records themselves do.
"""

import frappe

from missionsit.missionary_scope import fill_own_missionary, has_own_permission, is_new, own_conditions

ALL = "Mit Contacts All"

# Each contact doctype, with its name field and its phone fields. A new contact gets the first phone field.
CONTACT_DOCTYPES = {
	"Mit Contacts Associates": ("contact_name", ("phone",)),
	"Mit Contacts Business": ("contact_name", ("phone",)),
	"Mit Contacts Family": ("contact_name", ("phone",)),
	"Mit Contacts Friends": ("contact_name", ("phone",)),
	"Mit Contacts Guest": ("contact_name", ("phone",)),
	"Mit Contacts Home Team": ("contact_name", ("phone",)),
	"Mit Contacts Household Staff": ("contact_name", ("phone",)),
	"Mit Contacts Missionaries": ("contact_name", ("phone",)),
	"Mit Contacts Outreach": ("contact_name", ("phone",)),
	"Mit Contacts Partners": ("contact_name", ("phone",)),
	"Mit Contacts Reference": ("contact_name", ("phone",)),
	"Mit Contacts Supporter": ("full_name", ("phone", "mobile_no")),
	"Mit Contacts Tentmakers": ("contact_name", ("phone",)),
}


def get_row_values(doc) -> dict:
	"""The values of *doc*, a contact record, that its row in Mit Contacts All shows."""
	name_field, phone_fields = CONTACT_DOCTYPES[doc.doctype]
	return {
		"contact_name": doc.get(name_field),
		"missionary": doc.get("missionary"),
		"email": doc.get("email"),
		"phone": next((doc.get(field) for field in phone_fields if doc.get(field)), None),
	}


def sync_row(doc, method=None) -> None:
	"""on_update of a contact doctype: write *doc*'s row in Mit Contacts All."""
	if doc.flags.from_all_contacts:
		return
	values = get_row_values(doc)
	row = frappe.db.get_value(ALL, {"contact_doctype": doc.doctype, "contact": doc.name})
	if row:
		frappe.db.set_value(ALL, row, values)
		return
	all_doc = frappe.get_doc({"doctype": ALL, "contact_doctype": doc.doctype, "contact": doc.name, **values})
	all_doc.flags.from_contact = True
	all_doc.insert(ignore_permissions=True)


def drop_row(doc, method=None) -> None:
	"""on_trash of a contact doctype: remove *doc*'s row. Frappe runs on_trash before it checks links,
	so the row does not block the delete."""
	frappe.db.delete(ALL, {"contact_doctype": doc.doctype, "contact": doc.name})


def create_contact(all_doc) -> None:
	"""Create the real record of *all_doc*'s kind from its values, as the user, and link *all_doc* to it.
	A Missionary's contact is under their own name even when they leave Missionary empty."""
	if all_doc.contact_doctype not in CONTACT_DOCTYPES:
		frappe.throw(frappe._("Choose a contact type."))
	fill_own_missionary(all_doc)
	name_field, phone_fields = CONTACT_DOCTYPES[all_doc.contact_doctype]
	contact = frappe.get_doc(
		{
			"doctype": all_doc.contact_doctype,
			name_field: all_doc.contact_name,
			"missionary": all_doc.missionary,
			"email": all_doc.email,
			phone_fields[0]: all_doc.phone,
		}
	)
	contact.flags.from_all_contacts = True
	contact.insert()
	all_doc.contact = contact.name
	all_doc.missionary = contact.missionary


def fill_all() -> None:
	"""Write the row of every contact, adding the ones that are missing. Safe to run again."""
	for doctype in CONTACT_DOCTYPES:
		for name in frappe.get_all(doctype, pluck="name"):
			sync_row(frappe.get_doc(doctype, name))


def get_readable_kinds(user: str) -> list[str]:
	"""The contact doctypes that *user*'s roles may read."""
	return [doctype for doctype in CONTACT_DOCTYPES if frappe.has_permission(doctype, "read", user=user)]


def get_permission_query_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: the user's own rows, of the kinds of contact they may read."""
	user = user or frappe.session.user
	kinds = get_readable_kinds(user)
	if not kinds:
		return "1=0"
	conditions = [own_conditions(user, ALL)]
	if len(kinds) < len(CONTACT_DOCTYPES):
		conditions.append(
			f"`tab{ALL}`.`contact_doctype` in ({', '.join(frappe.db.escape(k) for k in kinds)})"
		)
	return " and ".join(condition for condition in conditions if condition)


def has_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: the user's own row, of a kind of contact they may read."""
	user = user or frappe.session.user
	if not has_own_permission(doc, ptype, user):
		return False
	if doc.get("contact_doctype") not in CONTACT_DOCTYPES:
		return is_new(doc, ptype)
	return bool(frappe.has_permission(doc.contact_doctype, "read", user=user))
