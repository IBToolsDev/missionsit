# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give the records of a trip, a furlough, a project and the like the missionary that they are fetched from.

Those records now go along when their trip or furlough goes to another missionary
(missionsit.missionary_scope). This moves the ones that stayed behind before. Running it again changes nothing.
"""

import frappe
from frappe.query_builder.functions import IfNull

from missionsit.missionary_scope import get_fetched_missionaries


def execute():
	for doctype, link, source in get_fetched_missionaries():
		record, origin = frappe.qb.DocType(doctype), frappe.qb.DocType(source)
		stale = (
			frappe.qb.from_(record)
			.join(origin)
			.on(origin.name == record[link])
			.select(record.name, origin.missionary)
			.where(IfNull(record.missionary, "") != IfNull(origin.missionary, ""))
		).run()
		for name, missionary in stale:
			frappe.db.set_value(doctype, name, "missionary", missionary, update_modified=False)
