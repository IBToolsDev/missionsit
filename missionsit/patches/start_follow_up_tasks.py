# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Turn the morning tasks on where the Correspondence settings were saved before they had them.

A saved settings page reads a switch that it does not know as off. The tasks for an anniversary card also get
their own tag, which tells that a card is planned already.
"""

import frappe

SETTINGS = "Mit Configs Correspondence Settings"
NEW_FIELDS = ("birthday_tasks", "anniversary_tasks", "lapsed_tasks", "lapsed_days")


def execute():
	saved = frappe.db.get_singles_dict(SETTINGS)
	for fieldname in NEW_FIELDS:
		if saved and fieldname not in saved:
			default = frappe.get_meta(SETTINGS).get_field(fieldname).default
			frappe.db.set_single_value(SETTINGS, fieldname, default, update_modified=False)

	cards = {"tag": "Other", "task_type": "Letter", "title": ["like", "Send % an anniversary card"]}
	frappe.db.set_value(
		"Mit Correspondence Ministry Task", cards, "tag", "Anniversary", update_modified=False
	)
