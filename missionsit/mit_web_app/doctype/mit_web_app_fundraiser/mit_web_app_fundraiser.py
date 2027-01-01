# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fundraiser: a person, family, class or team who raises money for a Peer-to-Peer campaign.

A gift that names a fundraiser counts toward it and toward its campaign. What it has raised is worked out
again whenever such a gift is added, changed, moved to another fundraiser or deleted. It counts the gifts in
its own currency, and the form says how many are left out.
"""

import frappe
from frappe import _

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_outreach.outreach_record import OutreachRecord
from missionsit.module_home import left_out_text, sum_in_currency

FUNDRAISER = "Mit Web App Fundraiser"
CAMPAIGN = "Mit Web App Campaign"
DONATION = "Mit Stewardship Donation"


class MitWebAppFundraiser(OutreachRecord):
	"""Someone who raises money for a campaign."""

	parent_link = "campaign"

	def onload(self):
		self.set_onload("left_out", left_out_text(get_raised(self.name, self.currency)[1]))

	def validate(self):
		super().validate()
		if frappe.db.get_value(CAMPAIGN, self.campaign, "campaign_type") != "Peer-to-Peer":
			frappe.throw(
				_("{0} is not a Peer-to-Peer campaign. Change its type to Peer-to-Peer first.").format(
					frappe.db.get_value(CAMPAIGN, self.campaign, "campaign_name")
				)
			)
		if self.missionary:
			check_contact_in_reach(self.missionary, self.supporter)
		self.check_campaign_kept()
		self.update(get_raised(self.name, self.currency)[0])

	def check_campaign_kept(self) -> None:
		"""Refuse another campaign once gifts name this fundraiser, since they count toward the first one."""
		if self.has_value_changed("campaign") and frappe.db.exists(DONATION, {"fundraiser": self.name}):
			frappe.throw(_("This fundraiser has gifts, so its campaign cannot change."))


def get_raised(fundraiser: str, currency: str | None) -> tuple[dict, int]:
	"""What the gifts that name *fundraiser* add up to in *currency*, and how many gifts there are. Also how
	many are in another currency, and so not in the amount."""
	gifts = frappe.get_all(
		DONATION, filters={"fundraiser": fundraiser}, fields=["amount", "currency"], as_list=True
	)
	raised, left_out = sum_in_currency(gifts, currency)
	return {"amount_raised": raised, "gift_count": len(gifts)}, left_out


def refresh_raised(fundraiser: str) -> None:
	"""Store on *fundraiser* what it has raised."""
	currency = frappe.db.get_value(FUNDRAISER, fundraiser, "currency")
	frappe.db.set_value(FUNDRAISER, fundraiser, get_raised(fundraiser, currency)[0], update_modified=False)


def check_gift(doc, method=None) -> None:
	"""validate of a gift: its fundraiser is the same missionary's, and gives the gift its campaign."""
	if not doc.get("fundraiser"):
		return
	campaign, missionary = frappe.db.get_value(FUNDRAISER, doc.fundraiser, ["campaign", "missionary"])
	if missionary and missionary != doc.missionary:
		frappe.throw(_("This fundraiser belongs to another missionary."), frappe.PermissionError)
	if doc.campaign and doc.campaign != campaign:
		frappe.throw(
			_("This fundraiser is for the campaign {0}.").format(
				frappe.db.get_value(CAMPAIGN, campaign, "campaign_name")
			)
		)
	doc.campaign = campaign


def refresh_for_gift(doc, method=None) -> None:
	"""on_update and after_delete of a gift: work out again what its fundraiser has raised, and the one it
	named before."""
	before = doc.get_doc_before_save()
	for name in {doc.get("fundraiser"), before and before.get("fundraiser")} - {None, ""}:
		refresh_raised(name)
