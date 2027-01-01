# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""A deputation record belongs to one missionary: their requests to churches, their travel, the offerings they
received, their notes of each conversation. Who reaches it is decided in missionsit.reach."""

import frappe


def set_own_missionary(doc) -> None:
	"""Fill in the missionary of whoever saves a record that names none."""
	if not doc.get("missionary"):
		doc.missionary = frappe.db.get_value(
			"Mit Directory Missionaries", {"user": frappe.session.user}, "name"
		)
