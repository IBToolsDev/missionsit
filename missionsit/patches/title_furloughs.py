# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fill the title that a furlough now shows in the lists of its travel, housing and other records."""

import frappe

from missionsit.mit_furlough.doctype.mit_furlough.mit_furlough import make_title
from missionsit.mit_furlough.furlough_record import FURLOUGH


def execute():
	for row in frappe.get_all(FURLOUGH, fields=["name", "missionary_name", "start_date"]):
		title = make_title(row.missionary_name, row.start_date)
		frappe.db.set_value(FURLOUGH, row.name, "furlough_title", title, update_modified=False)
