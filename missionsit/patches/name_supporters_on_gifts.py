# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fill the Supporter Name that gifts, pledges and recurring gifts now show as their title."""

import frappe

from missionsit.mit_contacts.doctype.mit_contacts_supporter.mit_contacts_supporter import (
	SUPPORTER,
	TITLED_BY_SUPPORTER,
)


def execute():
	supporter = frappe.qb.DocType(SUPPORTER)
	for doctype in TITLED_BY_SUPPORTER:
		record = frappe.qb.DocType(doctype)
		named = frappe.qb.update(record).join(supporter).on(supporter.name == record.supporter)
		named.set(record.supporter_name, supporter.full_name).run()
