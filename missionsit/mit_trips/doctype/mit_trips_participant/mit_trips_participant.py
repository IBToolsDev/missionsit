# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip Participant: a person going on a Trip, with a personal fundraising goal and the trip's requirements
to meet.

Each participant gets the requirements their trip asks for, such as a passport or a signed waiver, and marks
each one as it comes in. A requirement that is still missing, lacks the copy or the expiry date it asks for,
or expires before the trip ends, keeps the participant on the Trips home's list of team members who are not
ready yet.

Their prayer partners are a table on the participant (see mit_trips_prayer_partner.py).
"""

import frappe
from frappe.model.document import Document

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_trips.doctype.mit_trips_prayer_partner.mit_trips_prayer_partner import fill_partner_rows
from missionsit.module_home import left_out_text, sum_in_currency

PARTICIPANT = "Mit Trips Participant"
DONATION = "Mit Stewardship Donation"


class MitTripsParticipant(Document):
	"""A person going on a Trip, with a personal fundraising goal."""

	def validate(self):
		if not self.supporter and not self.full_name:
			frappe.throw(frappe._("Provide a Supporter or a Full Name."))
		self._check_new_supporters()
		self._sync_from_supporter()
		if self.trip and self.has_value_changed("trip"):
			self.take_trip_requirements()
		if self.trip and self.is_new():
			if not self.fundraising_goal:
				self.fundraising_goal = frappe.db.get_value("Mit Trips", self.trip, "cost_per_person") or 0
		if self.email:
			frappe.utils.validate_email_address(self.email, throw=True)
		fill_partner_rows(self)
		self.amount_raised = self.get_amount_raised()[0]
		if before := self.get_doc_before_save():
			# Set by the daily reminders and by a trip's report, also while the form is open.
			self.feedback_key = before.feedback_key
			self.feedback_requested_on = before.feedback_requested_on
			self.requirements_reminded_on = before.requirements_reminded_on
			self.payment_reminded_for = before.payment_reminded_for
			thanked = {row.name: row.thanked_on for row in before.prayer_partners}
			for row in self.prayer_partners:
				row.thanked_on = thanked.get(row.name, row.thanked_on)
			if before.trip != self.trip:
				# What was sent was about the other trip.
				self.requirements_reminded_on = self.payment_reminded_for = self.feedback_requested_on = None

	def on_update(self):
		before = self.get_doc_before_save()
		if not before or (before.trip, before.status) != (self.trip, self.status):
			for trip in {self.trip, before.trip if before else None} - {None}:
				refresh_trip_budget(trip, self.name)
			self.fundraising_goal = frappe.db.get_value(PARTICIPANT, self.name, "fundraising_goal")

	def after_delete(self):
		refresh_trip_budget(self.trip)

	def _check_new_supporters(self):
		"""The participant and their prayer partners are supporters of the trip's own missionary, because their
		name, email and phone are copied. Supporters chosen before this save stay."""
		before = self.get_doc_before_save()
		added = _get_supporters(self) - (_get_supporters(before) if before else set())
		if not added:
			return
		missionary = frappe.db.get_value("Mit Trips", self.trip, "missionary")
		if not missionary:
			frappe.throw(
				frappe._("This trip has no missionary, so type the name and email instead of a supporter.")
			)
		for supporter in sorted(added):
			check_contact_in_reach(missionary, supporter)

	def _sync_from_supporter(self):
		"""Copy name, email and phone from the linked Supporter when empty."""
		if not self.supporter:
			return
		supporter = frappe.db.get_value(
			"Mit Contacts Supporter",
			self.supporter,
			["full_name", "email", "phone"],
			as_dict=True,
		)
		if not supporter:
			return
		if not self.full_name:
			self.full_name = supporter.full_name
		if not self.email:
			self.email = supporter.email
		if not self.phone:
			self.phone = supporter.phone

	def onload(self):
		self.set_onload("left_out", left_out_text(self.get_amount_raised()[1]))
		if self.trip:
			payment = get_payment_progress(self, get_payment_schedule(self.trip))
			payment["currency"] = frappe.db.get_value("Mit Trips", self.trip, "currency")
			self.set_onload("payment", payment)

	def take_trip_requirements(self) -> None:
		"""Add what the trip asks for. Someone who moved here no longer owes what only their old trip asked."""
		required = get_trip_requirements(self.trip)
		if before := self.get_doc_before_save():
			only_old = set(get_trip_requirements(before.trip)) - set(required)
			for row in [r for r in self.requirements if r.status == "Missing" and r.requirement in only_old]:
				self.remove(row)
		self.add_trip_requirements(required)

	def add_trip_requirements(self, required: list[str]) -> bool:
		"""Add each of *required* that this participant does not have yet, as Missing. True when any was added."""
		have = {row.requirement for row in self.get("requirements") or []}
		missing = [name for name in required if name not in have]
		for name in missing:
			self.append("requirements", {"requirement": name, "status": "Missing"})
		return bool(missing)

	def get_amount_raised(self) -> tuple[float, int]:
		"""What the gifts for this participant add up to in the trip's currency, and how many in another one
		are left out."""
		return sum_in_currency(
			frappe.get_all(
				DONATION,
				filters={"trip_participant": self.name},
				fields=["amount", "currency"],
				as_list=True,
			),
			frappe.db.get_value("Mit Trips", self.trip, "currency"),
		)

	def recalculate_amount_raised(self) -> None:
		"""Store what the gifts for this participant add up to, and the trip's currency it is in."""
		currency = frappe.db.get_value("Mit Trips", self.trip, "currency")
		self.db_set(
			{"currency": currency, "amount_raised": self.get_amount_raised()[0]}, update_modified=False
		)


def refresh_trip_budget(trip: str, saving: str | None = None) -> None:
	"""Work out *trip*'s cost figures again after its team changed."""
	if trip and frappe.db.exists("Mit Trips", trip):
		frappe.get_doc("Mit Trips", trip).refresh_budget(saving)


def _get_supporters(participant) -> set[str]:
	"""The supporters that *participant* names, as the person who goes or as a prayer partner."""
	named = [participant.supporter, *(row.supporter for row in participant.get("prayer_partners") or [])]
	return {supporter for supporter in named if supporter}


def refresh_amount_raised(doc, method=None) -> None:
	"""on_update and after_delete of a Donation: work out again what its trip participant has raised, and the
	one it was moved from."""
	for participant in {doc.trip_participant, doc.get_value_before_save("trip_participant")}:
		if participant and frappe.db.exists(PARTICIPANT, participant):
			frappe.get_doc(PARTICIPANT, participant).recalculate_amount_raised()


def get_trip_requirements(trip: str) -> list[str]:
	"""The requirements *trip* asks of every participant, in order."""
	return frappe.get_all(
		"Mit Trips Requirement Link",
		filters={"parent": trip, "parenttype": "Mit Trips", "parentfield": "requirements"},
		pluck="requirement",
		order_by="idx asc",
	)


def get_trip_end(trip: str | None):
	"""The last day of *trip*, or its first when it has no end date yet."""
	if not trip:
		return None
	start, end = frappe.db.get_value("Mit Trips", trip, ["start_date", "end_date"]) or (None, None)
	return end or start


def get_open_requirements(participant, trip_end=None) -> list[str]:
	"""The requirements *participant* has not met: still Missing, without the copy or the expiry date the
	requirement asks for, or a copy that expires before *trip_end*."""
	return [
		row.requirement
		for row in participant.get("requirements") or []
		if row.status == "Missing" or (row.status != "Not Needed" and _is_incomplete(row, trip_end))
	]


def _is_incomplete(row, trip_end) -> bool:
	"""Whether *row*, which came in, lacks what its requirement asks for or runs out before *trip_end*."""
	# From the cache, because the Trips home reads this for every team member.
	asked = (
		frappe.get_cached_value(
			"Mit Trips Requirement", row.requirement, ["needs_attachment", "needs_expiry"], as_dict=True
		)
		or {}
	)
	if asked.get("needs_attachment") and not row.get("attachment"):
		return True
	if not row.expiry_date:
		return bool(asked.get("needs_expiry"))
	return bool(trip_end) and frappe.utils.getdate(row.expiry_date) < frappe.utils.getdate(trip_end)


def get_payment_schedule(trip: str) -> list:
	"""*trip*'s payments due from each participant, in date order."""
	return frappe.get_all(
		"Mit Trips Payment Due",
		filters={"parent": trip, "parenttype": "Mit Trips", "parentfield": "payment_schedule"},
		fields=["label", "due_date", "amount"],
		order_by="due_date asc, idx asc",
	)


def get_payment_progress(participant, schedule: list, on=None) -> dict:
	"""Where *participant* stands with *schedule* on the day *on* (today by default).

	The gifts toward their goal count against the payments in date order. "status" is Paid when every payment
	is covered, Behind when a payment due by *on* is not, On Track otherwise, and None with no schedule.
	"""
	if not schedule:
		return {"status": None}
	on = frappe.utils.getdate(on or frappe.utils.today())
	raised = participant.get("amount_raised") or 0
	total = sum(row.amount or 0 for row in schedule)
	due = sum(row.amount or 0 for row in schedule if frappe.utils.getdate(row.due_date) <= on)
	covered = 0
	upcoming = None
	for row in schedule:
		covered += row.amount or 0
		if covered > raised:
			upcoming = row
			break
	status = "Paid" if raised >= total else "Behind" if raised < due else "On Track"
	return {
		"status": status,
		"raised": raised,
		"due": due,
		"total": total,
		"short": max(due - raised, 0),
		"next_label": upcoming.label if upcoming else None,
		"next_date": str(upcoming.due_date) if upcoming else None,
		"next_amount": (covered - raised) if upcoming else 0,
	}
