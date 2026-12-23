# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Campaign: a time-boxed fundraising push toward a goal.

Each gift to the campaign adds up into what it has raised, and moves on what its matches have matched. The
campaign has no currency of its own: it raises money in the site's. Its page on the web app shows its news,
its matches and the way to give, and stays there after it has ended (missionsit.api.web.get_campaign).
"""

from urllib.parse import quote

import frappe
from frappe.model.document import Document

from missionsit.mit_web_app.doctype.mit_web_app_campaign_match.mit_web_app_campaign_match import (
	refresh_matches,
)
from missionsit.module_home import left_out_text, sum_in_currency

CAMPAIGN = "Mit Web App Campaign"
DONATION = "Mit Stewardship Donation"


class MitWebAppCampaign(Document):
	"""A time-boxed fundraising push toward a goal."""

	def onload(self):
		self.set_onload("left_out", left_out_text(self.get_amount_raised()[1]))

	def validate(self):
		self.validate_from_to_dates("start_date", "end_date")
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


def get_path(campaign: str) -> str:
	"""Where the web app shows *campaign*. An older campaign has its name for an ID, so it can hold any sign."""
	return "/missions/campaigns/" + quote(campaign, safe="")


def refresh_amount_raised(doc, method=None) -> None:
	"""on_update and after_delete of a Donation: work out again what its campaign has raised, and the one
	it was moved from."""
	for campaign in {doc.campaign, doc.get_value_before_save("campaign")}:
		if campaign and frappe.db.exists(CAMPAIGN, campaign):
			frappe.get_doc(CAMPAIGN, campaign).recalculate_amount_raised()
