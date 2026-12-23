# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fill the Church Name that visits, meeting requests, love offerings and verifications now show as their
title, and put the church's name in the follow-up tasks that show its ID.
"""

import frappe

from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	CHURCH,
	TITLED_BY_CHURCH,
)

TASK = "Mit Correspondence Ministry Task"


def execute():
	for doctype in TITLED_BY_CHURCH:
		named = frappe.get_all(doctype, filters={"church": ["is", "set"]}, pluck="church", distinct=True)
		churches = frappe.get_all(CHURCH, filters={"name": ["in", named]}, fields=["name", "church_name"])
		for church in churches:
			frappe.db.set_value(
				doctype,
				{"church": church.name},
				"church_name",
				church.church_name,
				update_modified=False,
			)

	visit, task = frappe.qb.DocType(TITLED_BY_CHURCH[0]), frappe.qb.DocType(TASK)
	followed = (
		frappe.qb.from_(visit)
		.join(task)
		.on(task.name == visit.follow_up_task)
		.select(task.name, task.title, visit.church, visit.church_name)
	).run(as_dict=True)
	for row in followed:
		if row.church and row.church_name and row.church in (row.title or ""):
			title = row.title.replace(row.church, row.church_name)[:140]
			frappe.db.set_value(TASK, row.name, "title", title, update_modified=False)
