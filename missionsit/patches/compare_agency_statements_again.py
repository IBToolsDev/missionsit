# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Compare every agency statement with the gifts again: one kept its old difference after a gift in its period
was recorded, corrected or deleted, and counted gifts in other currencies."""

import frappe

from missionsit.mit_stewardship.doctype.mit_stewardship_agency_statement.mit_stewardship_agency_statement import (
	STATEMENT,
	refresh_statement,
)


def execute():
	for name in frappe.get_all(STATEMENT, pluck="name"):
		refresh_statement(name)
