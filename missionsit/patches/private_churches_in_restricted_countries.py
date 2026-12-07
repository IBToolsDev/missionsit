# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Make the churches already in a Tier 1 country Private.

A church in one of those countries is always Private, and the rule runs when a church is saved.
This applies it to the churches that were in the directory before Visibility existed. Every other church stays
Public, so the public directory shows the same churches as before.
"""

import frappe

from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	RESTRICTED_COUNTRIES,
)

CHURCH = "Mit Directory Church"


def execute():
	frappe.db.sql(
		f"update `tab{CHURCH}` set visibility = 'Public' where visibility is null or visibility = ''"
	)
	frappe.db.set_value(
		CHURCH,
		{"country": ["in", list(RESTRICTED_COUNTRIES)]},
		"visibility",
		"Private",
		update_modified=False,
	)
