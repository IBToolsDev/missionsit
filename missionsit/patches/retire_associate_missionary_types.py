# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Move Associates off the Fellow Missionary and Mission Leader types, which were removed.

A record that keeps a removed Select value cannot be saved again. Such Associates become Other.
"""

import frappe

RETIRED = ("Fellow Missionary", "Mission Leader")


def execute():
	frappe.db.set_value(
		"Mit Contacts Associates",
		{"contact_type": ["in", RETIRED]},
		"contact_type",
		"Other",
		update_modified=False,
	)
