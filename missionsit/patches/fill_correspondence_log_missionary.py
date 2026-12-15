# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fill in the missionary on Correspondence Log entries that have none.

A Missionary read the log through "Only If Creator". They now read the entries whose missionary is theirs
(missionsit.missionary_scope), so an entry with no missionary would drop out of their view. This patch takes
the missionary who created the entry, or else the missionary of its supporter, so a missionary keeps the
notes they wrote.
"""

import frappe

LOG = "Mit Correspondence Log"


def execute():
	owners = dict(
		frappe.get_all(
			"Mit Directory Missionaries",
			filters={"user": ["is", "set"]},
			fields=["user", "name"],
			as_list=True,
		)
	)
	for row in frappe.get_all(
		LOG, filters={"missionary": ["is", "not set"]}, fields=["name", "supporter", "owner"]
	):
		missionary = owners.get(row.owner) or (
			row.supporter and frappe.db.get_value("Mit Contacts Supporter", row.supporter, "missionary")
		)
		if missionary:
			frappe.db.set_value(LOG, row.name, "missionary", missionary, update_modified=False)
