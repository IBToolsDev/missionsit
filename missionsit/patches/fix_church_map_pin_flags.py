# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Set Has Map Pin from the map location on every church.

The church import added pins to churches already in the directory without setting the flag, so the
Directory home counted those churches as having no pin. The flag is computed on save; this fixes the
churches saved before.
"""

import frappe

CHURCH = "Mit Directory Church"


def execute():
	if not frappe.db.has_column(CHURCH, "has_location"):
		return
	church = frappe.qb.DocType(CHURCH)
	has_pin = church.location.isnotnull() & (church.location != "")
	frappe.qb.update(church).set(church.has_location, 1).where(has_pin & (church.has_location == 0)).run()
	frappe.qb.update(church).set(church.has_location, 0).where(~has_pin & (church.has_location == 1)).run()
