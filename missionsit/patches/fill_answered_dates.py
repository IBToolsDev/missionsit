# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Date the Answered prayer requests that have no date with the day they were last changed, so that they
show among the answered."""

import frappe


def execute():
	frappe.db.sql(
		"""update `tabMit Prayer Request` set date_answered = date(modified)
		where status = 'Answered' and date_answered is null"""
	)
