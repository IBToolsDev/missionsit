# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give the private pictures of letters, pages, profiles and trips that readers already see a public copy.

A picture uploaded through its form field was private, so readers got a broken one. Later saves do the same
themselves (missionsit.pictures).
"""

import frappe

from missionsit.pictures import GIFT_PAGE, LOOK, PICTURE_FIELDS, TRIP, publish_shown_pictures

SHOWN = (
	LOOK,
	GIFT_PAGE,
	TRIP,
	"Mit Correspondence Prayer Letter",
	"Mit Correspondence Newsletter",
	"Mit Trips Update",
	"Mit Web App Missionary Profile Page",
	"Mit Web App Story",
	"Mit Web App Gallery",
	"Mit Web App Page",
	"Mit Web App Campaign",
	"Mit Web App Campaign Update",
	"Mit Web App Endorsement",
)


def execute():
	for doctype in SHOWN:
		for name in get_records_with_private_files(doctype):
			publish_shown_pictures(frappe.get_doc(doctype, name))


def get_records_with_private_files(doctype: str) -> set[str]:
	meta = frappe.get_meta(doctype)
	if meta.issingle:
		return {doctype}
	names = set()
	for table in (doctype, *(field.options for field in meta.get_table_fields())):
		fields = frappe.get_meta(table).get("fields", {"fieldtype": ["in", PICTURE_FIELDS]})
		if not fields:
			continue
		is_row = table != doctype
		names |= set(
			frappe.get_all(
				table,
				filters={"parenttype": doctype} if is_row else None,
				or_filters=[[field.fieldname, "like", "%/private/files/%"] for field in fields],
				pluck="parent" if is_row else "name",
			)
		)
	return names
