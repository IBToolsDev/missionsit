# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Campaign Update: news posted on a campaign's page. It takes its missionary from the campaign, and keeps
what the campaign had raised when it was first saved."""

import frappe

from missionsit.mit_outreach.outreach_record import OutreachRecord

CAMPAIGN = "Mit Web App Campaign"


class MitWebAppCampaignUpdate(OutreachRecord):
	"""News posted on a campaign's page."""

	parent_link = "campaign"

	def before_insert(self):
		self.raised_when_posted = frappe.db.get_value(CAMPAIGN, self.campaign, "amount_raised") or 0
