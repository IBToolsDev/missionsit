# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Decision: a person who trusted Christ, rededicated their life or answered a call to ministry.

The campaign it names counts its decisions, and its follow-ups set the days of the last and the next one.
"""

import frappe
from frappe.utils import cint

from missionsit.mit_outreach.outreach_record import OutreachRecord

DECISION = "Mit Outreach Decision"
CAMPAIGN = "Mit Outreach Campaign"


class MitOutreachDecision(OutreachRecord):
	"""A decision for Christ, and its follow up."""

	linked = ("campaign", "activity", "group", "project", "target_area")

	def on_update(self):
		update_decision_count(self.campaign)
		before = self.get_doc_before_save()
		if before and before.campaign != self.campaign:
			update_decision_count(before.campaign)

	def on_trash(self):
		update_decision_count(self.campaign, leave_out=self.name)


def update_decision_count(campaign: str | None, leave_out: str | None = None) -> None:
	"""Count the decisions that name *campaign* on it, leaving out *leave_out*, a decision being deleted."""
	if not campaign:
		return
	filters = {"campaign": campaign}
	if leave_out:
		filters["name"] = ["!=", leave_out]
	count = cint(frappe.db.count(DECISION, filters))
	frappe.db.set_value(CAMPAIGN, campaign, "decision_count", count, update_modified=False)
