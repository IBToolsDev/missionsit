# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give each pledge what its gifts add up to and the day of the last one.

Pledges did not keep them before. Their status stays as it is.
"""

import frappe

from missionsit.mit_stewardship.doctype.mit_stewardship_pledge.mit_stewardship_pledge import DONATION, PLEDGE


def execute():
	gifts = frappe.get_all(DONATION, filters={"pledge": ["is", "set"]}, pluck="pledge", distinct=True)
	for name in frappe.get_all(PLEDGE, filters={"name": ["in", gifts]}, pluck="name"):
		frappe.get_doc(PLEDGE, name).refresh_received()
