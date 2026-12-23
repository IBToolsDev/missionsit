# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""A prayer letter or newsletter after it has gone out, by an email campaign or by post."""

import frappe
from frappe.utils import today

from missionsit.mit_configs.editor.renderer import get_config


def mark_letter_sent(doctype: str, name: str, sent_on: str | None = None) -> None:
	"""Mark the letter *name* Sent, dated *sent_on* (or today) when it has no date: the Sending Plan finds it
	by both. Its last writer stays named, because only pictures that this person may open are published."""
	date_field = get_config(doctype)["date_field"]
	date, writer = frappe.db.get_value(doctype, name, [date_field, "modified_by"])
	values = {"status": "Sent", date_field: date or sent_on or today()}
	frappe.db.set_value(doctype, name, values, modified_by=writer)
