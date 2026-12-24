# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Mark the prayer letters and newsletters Sent that an email campaign or a postal mailing has sent.

Both left their letter in Draft, so the Correspondence home counted it as unfinished and the Sending Plan did
not find it. A letter without a date gets the day it went out. A campaign without a sent date was marked Sent by
hand and emailed nobody.
"""

import frappe
from frappe.utils import getdate

CAMPAIGN = "Mit Correspondence Email Campaign"
MAILING = "Mit Correspondence Postal Mailing"
LETTER = "Mit Correspondence Prayer Letter"
# What sent the letter, its field for the letter and for the day, then the letter and its own field for the day.
SENDERS = (
	(CAMPAIGN, "prayer_letter", "sent_date", LETTER, "letter_date"),
	(CAMPAIGN, "newsletter", "sent_date", "Mit Correspondence Newsletter", "issue_date"),
	(MAILING, "prayer_letter", "mailing_date", LETTER, "letter_date"),
)


def execute():
	for sender, link, sent_on, doctype, date_field in SENDERS:
		filters = {"status": "Sent", sent_on: ["is", "set"], link: ["is", "set"]}
		if sender == MAILING:
			filters["piece"] = "Prayer Letter"
		sent = dict(frappe.get_all(sender, filters=filters, fields=[link, sent_on], as_list=True))
		for letter in frappe.get_all(
			doctype, filters={"name": ["in", list(sent)], "status": "Draft"}, fields=["name", date_field]
		):
			date = letter[date_field] or getdate(sent[letter.name])
			frappe.db.set_value(
				doctype, letter.name, {"status": "Sent", date_field: date}, update_modified=False
			)
