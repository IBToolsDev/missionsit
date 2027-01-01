# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Campaign: a time-boxed fundraising push toward a goal.

What its gifts add up to is worked out again whenever it is saved, and whenever a gift to it is added, changed,
moved to another campaign or deleted, and so is what its matches have matched. The campaign has no currency of
its own: it raises money in the site's.
"""

import frappe
from frappe.model.document import Document

from missionsit.mit_web_app.doctype.mit_web_app_campaign_match.mit_web_app_campaign_match import (
	refresh_matches,
)
from missionsit.module_home import left_out_text, sum_in_currency
from missionsit.shared_names import check_name_once

CAMPAIGN = "Mit Web App Campaign"
DONATION = "Mit Stewardship Donation"


class MitWebAppCampaign(Document):
	"""A time-boxed fundraising push toward a goal."""

	def onload(self):
		self.set_onload("left_out", left_out_text(self.get_amount_raised()[1]))

	def validate(self):
		check_name_once(self)
		if self.start_date and self.end_date and self.end_date < self.start_date:
			frappe.throw(frappe._("End date must be on or after the start date."))
		self.amount_raised = self.get_amount_raised()[0]

	def after_rename(self, old: str, new: str, merge: bool = False):
		if merge:
			self.recalculate_amount_raised()

	def get_amount_raised(self) -> tuple[float, int]:
		"""What the gifts to this campaign add up to, and how many in another currency are left out."""
		return sum_in_currency(
			frappe.get_all(
				DONATION, filters={"campaign": self.name}, fields=["amount", "currency"], as_list=True
			)
		)

	def recalculate_amount_raised(self) -> None:
		"""Store what the campaign has raised, and what its matches have matched."""
		self.db_set("amount_raised", self.get_amount_raised()[0], update_modified=False)
		refresh_matches(self.name)


def refresh_amount_raised(doc, method=None) -> None:
	"""on_update and after_delete of a Donation: work out again what its campaign has raised, and the one
	it was moved from."""
	for campaign in {doc.campaign, doc.get_value_before_save("campaign")}:
		if campaign and frappe.db.exists(CAMPAIGN, campaign):
			frappe.get_doc(CAMPAIGN, campaign).recalculate_amount_raised()
