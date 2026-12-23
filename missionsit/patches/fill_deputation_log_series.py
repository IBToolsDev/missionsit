# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fill the hidden Series of the logs that came from the Church Contact Logs and Travel Logs.

merge_deputation_logs moved them without one on the sites that ran it first, and a required field that is
empty stops every save. The names of the logs stay as they are.
"""

import frappe

from missionsit.patches.merge_deputation_logs import NEW, SERIES


def execute():
	frappe.db.set_value(
		NEW, {"naming_series": ["is", "not set"]}, "naming_series", SERIES, update_modified=False
	)
