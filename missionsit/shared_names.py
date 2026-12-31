# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Names that several missionaries may use, such as a Building Fund or a Christmas letter.

These records have a series ID such as FUND-00001, and show their name (the title field) in forms, lists and
links. Records from before keep their ID, which is the name they had. One missionary uses a name once for each
kind of record, and so do the records that name no missionary.
"""

import frappe
from frappe import _


def check_name_once(doc) -> None:
	"""Refuse a name that another *doc* of the same missionary has."""
	field = doc.meta.title_field
	doc.set(field, (doc.get(field) or "").strip())
	before = doc.get_doc_before_save()
	if before and (before.get(field), before.missionary) == (doc.get(field), doc.missionary):
		return
	filters = {
		field: doc.get(field),
		"missionary": doc.missionary or ["is", "not set"],
		"name": ["!=", doc.name],
	}
	if frappe.db.exists(doc.doctype, filters):
		frappe.throw(
			_("There is already a {0} named {1}. Choose another name.").format(
				_(doc.doctype.split(" ", 2)[-1]), doc.get(field)
			),
			title=_("Name in use"),
		)
