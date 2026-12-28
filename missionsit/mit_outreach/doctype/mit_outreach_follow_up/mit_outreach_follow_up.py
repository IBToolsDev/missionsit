# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Follow-up: a visit, call or message to a person who made a decision, and when the next one is due.

It takes its missionary and person from the decision. The decision keeps the day of its latest follow-up
and the next day that one asks for, and moves from Not Yet to Following Up at its first follow-up.
"""

import frappe

from missionsit.mit_outreach.outreach_record import OutreachRecord

FOLLOW_UP = "Mit Outreach Follow Up"
DECISION = "Mit Outreach Decision"


class MitOutreachFollowUp(OutreachRecord):
	"""A visit, call or message to a person who made a decision."""

	linked = ("decision",)
	date_range = ("follow_up_date", "next_follow_up_on")
	parent_link = "decision"

	def before_validate(self):
		super().before_validate()
		if self.decision:
			decision = frappe.db.get_value(
				DECISION, self.decision, ["person_name", "follow_up_by"], as_dict=True
			)
			if decision:
				self.person_name = decision.person_name
				self.done_by = self.done_by or decision.follow_up_by
		if self.result == "Asked Not to Return":
			self.next_follow_up_on = None

	def on_update(self):
		update_decision(self.decision)
		before = self.get_doc_before_save()
		if before and before.decision != self.decision:
			update_decision(before.decision)

	def on_trash(self):
		update_decision(self.decision, leave_out=self.name)


def update_decision(decision: str | None, leave_out: str | None = None) -> None:
	"""Set the follow-up days of *decision* from its latest follow-up, leaving out *leave_out*, a follow-up
	being deleted. The decision's modified time changes, so a form open on the old days cannot save them back."""
	current = frappe.db.get_value(
		DECISION, decision, ["status", "last_follow_up_on", "next_follow_up_on"], as_dict=True
	)
	if not current:
		return
	filters = {"decision": decision}
	if leave_out:
		filters["name"] = ["!=", leave_out]
	latest = frappe.db.get_value(
		FOLLOW_UP,
		filters,
		["follow_up_date", "next_follow_up_on"],
		order_by="follow_up_date desc, creation desc",
		as_dict=True,
	)
	values = {
		"last_follow_up_on": latest.follow_up_date if latest else None,
		"next_follow_up_on": latest.next_follow_up_on if latest else None,
	}
	if latest and current.status == "Not Yet":
		values["status"] = "Following Up"
	changed = {field: value for field, value in values.items() if value != current[field]}
	if changed:
		frappe.db.set_value(DECISION, decision, changed)
