# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Campaign: a time-boxed fundraising push toward a goal.

What its gifts add up to is worked out again whenever a gift to it is added, changed, moved to another
campaign or deleted, and so is what its matches have matched.
"""

import frappe
from frappe.model.document import Document
from frappe.query_builder.functions import Sum

from missionsit.mit_web_app.doctype.mit_web_app_campaign_match.mit_web_app_campaign_match import (
	refresh_matches,
)


class MitWebAppCampaign(Document):
	"""A time-boxed fundraising push toward a goal."""

	def validate(self):
		if self.start_date and self.end_date and self.end_date < self.start_date:
			frappe.throw(frappe._("End date must be on or after the start date."))

	def recalculate_amount_raised(self):
		"""Sum linked Donations and store on *amount_raised*."""
		# Built with the query builder: Frappe v16 refuses SQL functions written as strings,
		# such as "SUM(amount)", in a field list.
		donation = frappe.qb.DocType("Mit Stewardship Donation")
		total = (
			frappe.qb.from_(donation)
			.select(Sum(donation.amount))
			.where(donation.campaign == self.name)
			.run()[0][0]
		)
		self.db_set("amount_raised", total or 0, update_modified=False)
		refresh_matches(self.name)


def refresh_amount_raised(doc, method=None):
	"""on_update and after_delete of a gift: work out again what its campaign has raised, and the one it
	named before."""
	before = doc.get_doc_before_save()
	for name in {doc.campaign, before and before.campaign} - {None, ""}:
		frappe.get_doc("Mit Web App Campaign", name).recalculate_amount_raised()
