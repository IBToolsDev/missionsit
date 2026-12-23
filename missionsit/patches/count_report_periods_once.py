# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Add up every ministry goal again, so that a quarterly or annual field report no longer counts the time
that shorter reports cover. A goal's modified stays."""

import frappe

from missionsit.mit_missionary.ministry_goals import GOAL, get_achieved


def execute():
	goals = frappe.get_all(GOAL, fields=["name", "missionary", "year", "measure", "achieved"])
	for goal in goals:
		achieved = get_achieved(goal.missionary, goal.year, goal.measure)
		if achieved != goal.achieved:
			frappe.db.set_value(GOAL, goal.name, "achieved", achieved, update_modified=False)
