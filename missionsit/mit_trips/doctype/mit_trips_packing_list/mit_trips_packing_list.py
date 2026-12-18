# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Packing List: a list of things to pack that a trip can start from.

Items marked Team Gear are carried once for the whole team and fill the trip's Team Gear table, where each
gets a team member who carries it. Each team member packs the other items; the reminder email before the
trip lists them.
"""

import frappe
from frappe.model.document import Document


class MitTripsPackingList(Document):
	"""A packing list a trip can start from."""


def get_packing_items(packing_list: str | None, for_team: bool) -> list:
	"""The items on *packing_list* that the team carries once (*for_team*), or that each person packs."""
	if not packing_list:
		return []
	return frappe.get_all(
		"Mit Trips Packing Item",
		filters={
			"parent": packing_list,
			"parenttype": "Mit Trips Packing List",
			"for_team": 1 if for_team else 0,
		},
		fields=["item", "quantity", "category", "notes"],
		order_by="idx asc",
	)
