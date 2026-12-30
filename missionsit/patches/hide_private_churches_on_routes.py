# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Work out the places and miles of every route plan again, so that a plan no longer keeps the town of a
church that its missionary may not read. A plan's modified stays."""

import frappe

from missionsit.mit_deputation.doctype.mit_deputation_route_plan.mit_deputation_route_plan import ROUTE


def execute():
	for name in frappe.get_all(ROUTE, pluck="name"):
		route = frappe.get_doc(ROUTE, name)
		route.work_out_distances()
		for stop in route.stops:
			values = {"place": stop.place, "miles_from_previous": stop.miles_from_previous or 0}
			frappe.db.set_value(stop.doctype, stop.name, values, update_modified=False)
		frappe.db.set_value(ROUTE, name, "total_miles", route.total_miles, update_modified=False)
