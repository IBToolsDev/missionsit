# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Move a page off the web addresses contact and updates, which the web app's forms use now. Visitors could
not open any page before, so no link to one breaks. Its menu links and short links follow it.
"""

import frappe

PAGE = "Mit Web App Page"


def execute():
	for route in ("contact", "updates"):
		name = frappe.db.get_value(PAGE, {"route": route})
		if name and not frappe.db.exists(PAGE, {"route": f"{route}-page"}):
			frappe.db.set_value(PAGE, name, "route", f"{route}-page", update_modified=False)
