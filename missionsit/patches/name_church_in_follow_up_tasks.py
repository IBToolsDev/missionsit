# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Name the church in the title of each follow-up task of a Church Visit. It showed the church's ID."""

import frappe

TASK = "Mit Correspondence Ministry Task"


def execute():
	for visit in frappe.get_all(
		"Mit Deputation Church Visit",
		filters={"follow_up_task": ["is", "set"], "church": ["is", "set"]},
		fields=["church", "follow_up_task"],
	):
		title = frappe.db.get_value(TASK, visit.follow_up_task, "title")
		name = frappe.db.get_value("Mit Directory Church", visit.church, "church_name")
		if title and name and visit.church in title:
			title = title.replace(visit.church, name)[:140]
			frappe.db.set_value(TASK, visit.follow_up_task, "title", title, update_modified=False)
