# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""What a Missionary's records take from them, and the rules that hold for every record of this app.

Missionaries share only church profiles to work together: the Church Directory (with an approved
Directory Access Request), Deputation Churches and the Church Map stay open to them. Contacts are never
shared. Who reaches which record is decided in missionsit.reach; this module fills in the missionary on what
they write, keeps private files with their record, and keeps a stored record where it is until somebody who
may change it moves it.
"""

import frappe
from frappe.utils import cstr

from missionsit.reach import MISSIONARY, is_unlimited

WRITE_TYPES = ("write", "submit", "cancel", "delete")


def missionary_for(user: str) -> str | None:
	"""The Missionary record of *user*, "" when they have none yet, or None when they are not a Missionary or
	are a System Manager."""
	if is_unlimited(user) or "Missionary" not in frappe.get_roles(user):
		return None
	return frappe.db.get_value(MISSIONARY, {"user": user}, "name") or ""


def fill_own_missionary(doc, method=None) -> None:
	"""before_validate: a Missionary's new record is under their own name. has_permission refuses a
	record under another missionary's name. What they send with a public form, they send as a visitor."""
	if doc.flags.from_public_form:
		return
	missionary = missionary_for(frappe.session.user)
	if missionary and not doc.get("missionary"):
		doc.missionary = missionary


def check_contact_in_reach(
	missionary: str | None, supporter: str | None = None, user: str | None = None
) -> None:
	"""Refuse a supporter of another missionary, and, for all but System Managers, a user other than themselves. A link
	field checks only that the record exists, and these records copy the person's email and mobile."""
	if supporter and frappe.db.get_value("Mit Contacts Supporter", supporter, "missionary") != missionary:
		frappe.throw(frappe._("{0} is not a supporter of this missionary.").format(supporter))
	if user and user != frappe.session.user and not is_unlimited(frappe.session.user):
		if not frappe.has_permission("User", "read", doc=user):
			frappe.throw(
				frappe._("You can choose only yourself as the user. Add other people as supporters.")
			)


# --- Files: with the record they are attached to ------------------------------------------------------


def file_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions for File: a private file of one of this app's records is listed for whoever
	finds that record in its own list, and for the user who added the file. Frappe's own rule asks only for
	the role."""
	user = user or frappe.session.user
	if "System Manager" in frappe.get_roles(user):
		return ""
	attached = frappe.get_all("File", {"is_private": 1}, pluck="attached_to_doctype", distinct=True)
	scoped = frappe.get_hooks("has_permission")
	limited = sorted(name for name in attached if name and is_ours(name) and name in scoped)
	if not limited:
		return ""
	rules = [
		"`tabFile`.`is_private` = 0",
		f"`tabFile`.`owner` = {frappe.db.escape(user)}",
		"`tabFile`.`attached_to_doctype` is null",
		f"`tabFile`.`attached_to_doctype` not in ({', '.join(map(frappe.db.escape, limited))})",
	]
	for name in limited:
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
	"""A reader may also send a copy of a record, as the print view does, so the stored record must be open to
	them too."""
	# Frappe leaves this flag on a document that it read from the database itself, and no request can set it.
	if "for_update" in doc.flags:
		return True
	stored = doc.name and frappe.db.exists(doc.doctype, doc.name)
	return not stored or frappe.has_permission(doc.doctype, ptype, doc=stored, user=user)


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
