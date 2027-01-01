# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Event: a free or low-cost event for missionaries, such as a retreat or an appreciation dinner.

Every member reads events; the person who posted one changes it. A missionary signs up with a Request,
and the places left are the places less the people of approved requests. An open event with no places left
is Full.
"""

import frappe
from frappe.model.document import Document

from missionsit.mit_marketplace.doctype.mit_marketplace_need.mit_marketplace_need import check_date_order


class MitMarketplaceEvent(Document):
	"""A free or low-cost event for missionaries."""

	def validate(self):
		check_date_order(self, "start_date", "end_date")
		self.places_left = self.get_places_left()
		if self.status == "Open" and self.capacity and not self.places_left:
			self.status = "Full"
		elif self.status == "Full" and self.places_left:
			self.status = "Open"

	def get_places_left(self) -> int | None:
		"""Places less the people of approved requests, or None when there is no limit."""
		if not self.capacity:
			return None
		taken = frappe.get_all(
			"Mit Marketplace Request",
			filters={"event": self.name, "status": ["in", ["Approved", "Used"]]},
			pluck="people",
		)
		return max(self.capacity - sum(people or 0 for people in taken), 0)

	def update_places(self) -> None:
		"""Count the places again after a request changes, and save."""
		self.flags.ignore_permissions = True
		self.save()
