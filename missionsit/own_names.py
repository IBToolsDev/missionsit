# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The name that a form fills in on a new record: a Missionary's or a Tentmaker's own.

A form asks for a required Missionary before the server can fill it in (fill_own_missionary). Frappe puts the
user default with the name of a link field into that field of a new record, so each such user has a default
with their own record. An admin works under nobody's name and has none.
"""

import frappe

from missionsit.missionary_scope import missionary_for
from missionsit.tentmaker_scope import tentmaker_for


def keep_own_names(doc, method=None) -> None:
	"""on_update and after_delete of a Missionary or a Tentmaker, and on_update of a User, whose roles count:
	the user default follows, also when the record goes to another user."""
	if doc.doctype == "User":
		users = {doc.name}
	else:
		before = doc.get_doc_before_save()
		users = {doc.user, before.user if before else None}
	for user in users:
		if user:
			remember_own_names(user)


def remember_own_names(user: str) -> None:
	"""Set the user defaults of *user* to their own records, and take away one that they do not work under."""
	for fieldname, record in (("missionary", missionary_for(user)), ("tentmaker", tentmaker_for(user))):
		if record:
			frappe.defaults.set_user_default(fieldname, record, user)
		elif frappe.db.exists("DefaultValue", {"parent": user, "defkey": fieldname}):
			frappe.defaults.clear_user_default(fieldname, user)
