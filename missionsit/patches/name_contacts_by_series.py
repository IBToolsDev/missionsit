# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give every Supporter and Missionary a series ID, such as SUP-00001 and MSN-00001.

Both were named by the person's name. Two people with the same name could not both be saved, and the
"already exists" error told a missionary about another missionary's supporter. `rename_doc` moves each
record to its next series ID and updates every Link and Dynamic Link to it, All Contacts rows included.
Then fill the Missionary Name that Furlough and Directory Access Request now show as their title.
"""

import frappe
from frappe.model.naming import make_autoname

SERIES = {"Mit Contacts Supporter": "SUP-.#####", "Mit Directory Missionaries": "MSN-.#####"}
TITLED_BY_MISSIONARY = ("Mit Furlough", "Mit Directory Access Request")


def execute():
	for doctype, series in SERIES.items():
		prefix = series.split(".")[0]
		old_names = frappe.get_all(
			doctype, filters={"name": ["not like", f"{prefix}%"]}, pluck="name", order_by="creation asc"
		)
		for name in old_names:
			new_name = make_autoname(series, doctype)
			frappe.rename_doc(doctype, name, new_name, force=True, merge=False, show_alert=False)
			frappe.db.set_value(doctype, new_name, "naming_series", series, update_modified=False)

	names = dict(
		frappe.get_all("Mit Directory Missionaries", fields=["name", "missionary_name"], as_list=True)
	)
	for doctype in TITLED_BY_MISSIONARY:
		for row in frappe.get_all(doctype, fields=["name", "missionary"]):
			frappe.db.set_value(
				doctype, row.name, "missionary_name", names.get(row.missionary), update_modified=False
			)
	frappe.db.commit()
