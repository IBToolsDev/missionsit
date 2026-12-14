# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Keep the line breaks of contact notes written before Notes became a text editor.

Notes on Missionaries and the seven contact kinds were plain text. The text editor reads its value as
HTML, so a plain note shows as one run-on paragraph. Wrap each line of a plain note in its own paragraph.
A note that already holds HTML is left as it is.
"""

import frappe
from frappe.utils import escape_html

DOCTYPES = (
	"Mit Contacts Associates",
	"Mit Contacts Business",
	"Mit Contacts Family",
	"Mit Contacts Friends",
	"Mit Directory Missionaries",
	"Mit Contacts Outreach",
	"Mit Contacts Partners",
	"Mit Contacts Tentmakers",
)


def execute():
	for doctype in DOCTYPES:
		for row in frappe.get_all(doctype, filters={"notes": ["is", "set"]}, fields=["name", "notes"]):
			if row.notes.lstrip().startswith("<"):
				continue
			html = "".join(f"<p>{escape_html(line)}</p>" for line in row.notes.splitlines() if line.strip())
			frappe.db.set_value(doctype, row.name, "notes", html, update_modified=False)
	frappe.db.commit()
