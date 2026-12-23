# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Pledge: a commitment from a supporter to give at a set amount and frequency.

The gifts that name a pledge add up into what it has received, in the pledge's own currency.
"""

from datetime import date

import frappe
from frappe.model.document import Document
from frappe.utils import flt

from missionsit.mit_deputation.doctype.mit_deputation_support_goal.mit_deputation_support_goal import (
	refresh_for_pledge,
)
from missionsit.mit_stewardship.doctype.mit_stewardship_fund.mit_stewardship_fund import fill_fund
from missionsit.module_home import left_out_text

PLEDGE = "Mit Stewardship Pledge"
DONATION = "Mit Stewardship Donation"


class MitStewardshipPledge(Document):
	"""A commitment from a supporter to give at a set amount and frequency."""

	def onload(self):
		self.set_onload("left_out", left_out_text(self.get_received()[2]))

	def validate(self):
		if flt(self.amount) <= 0:
			frappe.throw(frappe._("Pledge amount must be greater than zero."))
		if self.end_date and self.start_date and self.end_date < self.start_date:
			frappe.throw(frappe._("End Date cannot be before Start Date."))
		self._sync_missionary_from_supporter()
		fill_fund(self)
		self.received, self.last_gift_on, _left_out = self.get_received()

	def _sync_missionary_from_supporter(self):
		"""Set missionary from the supporter record when not already set."""
		if not self.missionary and self.supporter:
			self.missionary = frappe.db.get_value("Mit Contacts Supporter", self.supporter, "missionary")

	def get_received(self) -> tuple[float, date | None, int]:
		"""What the gifts to this pledge add up to, the day of the last one, and how many in another currency
		do not count."""
		own = self.currency or frappe.db.get_default("currency")
		gifts = frappe.get_all(
			DONATION, filters={"pledge": self.name}, fields=["amount", "currency", "donation_date"]
		)
		counted = [gift for gift in gifts if (gift.currency or own) == own]
		received = flt(sum(gift.amount for gift in counted), 9)
		last = max((gift.donation_date for gift in counted), default=None)
		return received, last, len(gifts) - len(counted)

	def refresh_received(self) -> None:
		"""Store what the pledge has received."""
		received, last, _left_out = self.get_received()
		self.db_set({"received": received, "last_gift_on": last}, update_modified=False)


def refresh_for_gift(doc, method=None) -> None:
	"""on_update and after_delete of a Donation: work out again what its pledge has received, and the one it
	was moved from. A promised pledge is giving as soon as a gift has come in."""
	for name in {doc.pledge, doc.get_value_before_save("pledge")}:
		if not name or not frappe.db.exists(PLEDGE, name):
			continue
		pledge = frappe.get_doc(PLEDGE, name)
		pledge.refresh_received()
		if pledge.status == "Promised" and pledge.received:
			pledge.db_set("status", "Giving")
			refresh_for_pledge(pledge)
