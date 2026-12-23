# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Mark the prayer letters and newsletters Sent that a campaign has emailed.

A campaign left its letter in Draft, so the Correspondence home counted it as unfinished and the Sending Plan
did not find it. A letter without a date gets the day it was emailed. A campaign without a sent date was marked
Sent by hand and emailed nobody.
"""

import frappe
from frappe.utils import getdate

CAMPAIGN = "Mit Correspondence Email Campaign"
LETTERS = (
	("Mit Correspondence Prayer Letter", "prayer_letter", "letter_date"),
	("Mit Correspondence Newsletter", "newsletter", "issue_date"),
)


def execute():
	for doctype, link, date_field in LETTERS:
		emailed = dict(
			frappe.get_all(
				CAMPAIGN,
				filters={"status": "Sent", "sent_date": ["is", "set"], link: ["is", "set"]},
				fields=[link, "sent_date"],
				as_list=True,
			)
		)
		for letter in frappe.get_all(
			doctype, filters={"name": ["in", list(emailed)], "status": "Draft"}, fields=["name", date_field]
		):
			date = letter[date_field] or getdate(emailed[letter.name])
			frappe.db.set_value(
				doctype, letter.name, {"status": "Sent", date_field: date}, update_modified=False
			)
