# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give each ledger line, and each gift's thank-you, the missionary of the record it comes from.

A gift, expense, transfer or claim that was moved to another missionary left its General Ledger lines, and a
gift its thank-you, with the first one. They now move along when the record is saved
(missionsit.mit_stewardship.ledger, mit_correspondence_gift_thank_you.py). This moves those left behind.
"""

import frappe

LEDGER = "Mit Stewardship General Ledger"
THANKS = "Mit Correspondence Gift Thank You"
DONATION = "Mit Stewardship Donation"
SOURCES = (
	DONATION,
	"Mit Stewardship Expense",
	"Mit Stewardship Fund Transfer",
	"Mit Stewardship Reimbursement",
)


def execute():
	for doctype in SOURCES:
		follow(LEDGER, f"entry.source_doctype = '{doctype}' and entry.source_name = source.name", doctype)
	follow(THANKS, "entry.donation = source.name", DONATION)


def follow(doctype: str, link: str, source: str) -> None:
	"""Set the missionary of each *doctype* to that of the *source* it comes from, joined by *link*."""
	frappe.db.sql(
		f"""update `tab{doctype}` entry join `tab{source}` source on {link}
		set entry.missionary = source.missionary
		where source.missionary != '' and ifnull(entry.missionary, '') != source.missionary"""
	)
