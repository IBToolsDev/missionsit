# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Decision: a person who trusted Christ, rededicated their life or answered a call to ministry.

The campaign it names counts its decisions, and its follow-ups set the days of the last and the next one.
"""

import frappe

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

	def after_delete(self):
		update_decision_count(self.campaign)


def get_decision_count(campaign: str) -> int:
	"""How many decisions name *campaign*."""
	return frappe.db.count(DECISION, {"campaign": campaign})


def update_decision_count(campaign: str | None) -> None:
	"""Store on *campaign* how many decisions name it."""
	if campaign:
		frappe.db.set_value(
			CAMPAIGN, campaign, "decision_count", get_decision_count(campaign), update_modified=False
		)
