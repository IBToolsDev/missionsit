# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The people in a prayer record's table: who came to a prayer meeting, or who joins a fast.

Each row names a supporter, a user, or only a name. A supporter must be one of the record's missionary's,
and a Missionary may name only themselves as a user, as on a prayer commitment
(missionsit.missionary_scope.check_contact_in_reach). The row's name is filled in from the supporter
or user when it is left empty.
"""

import frappe
from frappe import _

from missionsit.missionary_scope import check_contact_in_reach

SUPPORTER = "Mit Contacts Supporter"


def check_people(doc, table: str, name_field: str) -> None:
	"""Fill in and check each row of *doc*'s *table*, whose name is in *name_field*."""
	before = doc.get_doc_before_save()
	users_before = {row.user for row in before.get(table)} if before else set()
	for row in doc.get(table):
		check_contact_in_reach(
			doc.missionary, row.supporter, row.user if row.user not in users_before else None
		)
		if not row.get(name_field):
			row.set(name_field, _full_name(row))
		if not row.get(name_field):
			frappe.throw(_("Row {0}: choose a supporter or a user, or enter a name.").format(row.idx))


def check_same_missionary(doc, doctype: str, field: str, message: str) -> None:
	"""Refuse with *message* a *doctype* in *doc*'s *field* that belongs to another missionary."""
	value = doc.get(field)
	if value and frappe.db.get_value(doctype, value, "missionary") != doc.missionary:
		frappe.throw(message)


def _full_name(row) -> str | None:
	if row.supporter:
		return frappe.db.get_value(SUPPORTER, row.supporter, "full_name")
	if row.user:
		return frappe.db.get_value("User", row.user, "full_name")
	return None
