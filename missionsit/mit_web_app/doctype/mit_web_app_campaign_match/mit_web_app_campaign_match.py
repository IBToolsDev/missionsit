# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Campaign Match: someone who matches the gifts to a Matching campaign, up to a limit.

What is matched so far is the gifts to the campaign since the match started, times the ratio, up to the
limit. It is worked out again whenever a gift to the campaign changes (refresh_matches). A match that
reaches its limit is Met, until it is marked Paid.
"""

import frappe
from frappe import _
from frappe.desk.search import get_link_title

from missionsit.mit_outreach.outreach_record import OutreachRecord
from missionsit.module_home import left_out_text, sum_in_currency

MATCH = "Mit Web App Campaign Match"
CAMPAIGN = "Mit Web App Campaign"
DONATION = "Mit Stewardship Donation"


class MitWebAppCampaignMatch(OutreachRecord):
	"""Someone who matches the gifts to a campaign."""

	parent_link = "campaign"

	def onload(self):
		self.set_onload("left_out", left_out_text(get_given(self)[1]))

	def validate(self):
		super().validate()
		if frappe.db.get_value(CAMPAIGN, self.campaign, "campaign_type") != "Matching":
			frappe.throw(
				_("{0} is not a Matching campaign. Change its type to Matching first.").format(
					get_link_title(CAMPAIGN, self.campaign)
				)
			)
		if (self.match_ratio or 0) <= 0 or (self.cap or 0) <= 0:
			frappe.throw(_("The ratio and the limit must be more than 0."))
		self.matched_so_far = get_matched(self)
		self.status = get_status(self.status, self.matched_so_far, self.cap)


def get_given(match) -> tuple[float, int]:
	"""The gifts to *match*'s campaign since it started, in the match's currency, and how many in another
	one are left out."""
	return sum_in_currency(
		frappe.get_all(
			DONATION,
			filters={"campaign": match.campaign, "donation_date": [">=", match.starts_on]},
			fields=["amount", "currency"],
			as_list=True,
		),
		match.currency,
	)


def get_matched(match) -> float:
	"""What *match* has matched of the gifts to its campaign since it started."""
	return round(min(match.cap, get_given(match)[0] * match.match_ratio), 2)


def get_status(status: str, matched: float, cap: float) -> str:
	"""*status*, moved on to Matching or Met by what is matched, unless the match is already Paid."""
	if status == "Paid":
		return status
	if matched >= cap:
		return "Met"
	return "Matching" if matched > 0 else "Promised"


def refresh_matches(campaign: str) -> None:
	"""Work out again what each match on *campaign* has matched."""
	for name in frappe.get_all(MATCH, filters={"campaign": campaign}, pluck="name"):
		match = frappe.get_doc(MATCH, name)
		matched = get_matched(match)
		match.db_set(
			{"matched_so_far": matched, "status": get_status(match.status, matched, match.cap)},
			update_modified=False,
		)
