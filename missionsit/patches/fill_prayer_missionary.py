# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fill in the missionary on prayer requests, teams and updates that a missionary made without one.

A Missionary read these through "Only If Creator". They now read the records whose missionary is theirs
(missionsit.missionary_scope), so a record a missionary made with no missionary set would drop out of
their view. This patch sets it from the record's creator. Requests sent from the web app have no
missionary and stay as they are.
"""

import frappe

DOCTYPES = ("Mit Prayer Request", "Mit Prayer Team", "Mit Prayer Update")
MISSIONARY = "Mit Directory Missionaries"


def execute():
	owners = dict(
		frappe.get_all(MISSIONARY, filters={"user": ["is", "set"]}, fields=["user", "name"], as_list=True)
	)
	if not owners:
		return
	for doctype in DOCTYPES:
		for row in frappe.get_all(
			doctype, filters={"missionary": ["is", "not set"]}, fields=["name", "owner"]
		):
			if row.owner in owners:
				frappe.db.set_value(doctype, row.name, "missionary", owners[row.owner], update_modified=False)
