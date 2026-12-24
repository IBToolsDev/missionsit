# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip: a short-term missions trip that participants raise support for.

A trip has an itinerary of stops in order, and a list of requirements, such as a passport or a signed
waiver, that every participant must meet. Each participant gets the trip's requirements to tick off
(Mit Trips Participant), and the trip and its stops show on the Trips Map (Mit Trips Map).

Its budget lists the planned costs, for the whole team or for each person, and gives the cost per person,
which a participant's fundraising goal starts at and follows until somebody changes it. What was spent comes
from the Stewardship Expenses that name the trip; trip money is kept only in Stewardship. The payment schedule
says what each participant raises or pays by when (see get_payment_progress in mit_trips_participant.py).

A trip also keeps its host (church or ministry, contact and lodging), the team gear and who carries it,
which a packing list fills, and the duties of each day. The team gets reminder emails unless the trip's
Send Reminders is off (reminders.py). Its emergency plan is on the Plan tab (emergency.py).
"""

import frappe
from frappe.model.document import Document
from frappe.utils import flt

from missionsit.missionary_scope import ADMIN_ROLES
from missionsit.mit_trips import emergency
from missionsit.mit_trips.doctype.mit_trips_packing_list.mit_trips_packing_list import get_packing_items
from missionsit.mit_trips.doctype.mit_trips_update.mit_trips_update import check_on_trip
from missionsit.module_home import left_out_text, sum_in_currency

PARTICIPANT = "Mit Trips Participant"
EXPENSE = "Mit Stewardship Expense"
ON_TEAM = ("Accepted", "Confirmed", "Completed")


class MitTrips(Document):
	"""A short-term missions trip that participants raise support for."""

	def onload(self):
		self.set_onload("left_out", left_out_text(self.get_spent()[1]))

	def validate(self):
		self.validate_from_to_dates("start_date", "end_date")
		self.set_budget()
		self.warn_schedule_against_cost()
		self.fill_gear()
		check_on_trip(
			[row.participant for row in self.get("duties") or []]
			+ [row.assigned_to for row in self.get("gear") or []],
			self.name,
		)
		emergency.check_emergency_plan(self)
		self.spent = self.get_spent()[0]

	def on_update(self):
		before = self.get_doc_before_save()
		had = {row.requirement for row in before.get("requirements") or []} if before else set()
		if set(self.required) - had:
			self.give_requirements_to_participants()
		if before and before.currency != self.currency:
			self.refresh_participants()
		if before:
			self.follow_cost(before.cost_per_person)

	def after_rename(self, old: str, new: str, merge: bool = False):
		if merge:
			self.refresh_spent()
			self.refresh_participants()
			self.refresh_budget()
			self.give_requirements_to_participants()

	@property
	def team_count(self) -> int:
		"""How many are on the team: accepted, confirmed or back from the trip."""
		if self.is_new():
			return 0
		return frappe.db.count(PARTICIPANT, {"trip": self.name, "status": ["in", ON_TEAM]})

	def get_team_contacts(self) -> list[dict]:
		"""The team's phones and rooms for the Emergency Card, and more for a reader allowed it."""
		return emergency.get_team_contacts(self.name)

	def get_local_contacts(self) -> list[dict]:
		"""The local contacts to print on the Emergency Card."""
		return emergency.get_local_contacts(self.name)

	def set_budget(self) -> None:
		"""The planned cost from the budget lines, and the cost for each person on the team. With no planned
		size and nobody on the team yet, a person costs what the per-person lines say."""
		size = self.team_size or self.team_count
		rows = self.get("budget") or []
		per_person = sum(row.planned or 0 for row in rows if row.per_person)
		self.budget_total = per_person * size + sum(row.planned or 0 for row in rows if not row.per_person)
		self.cost_per_person = self.budget_total / size if size else per_person

	def refresh_budget(self, saving: str | None = None) -> None:
		"""Work out the cost figures again after the team changed, for a trip with no planned team size.
		*saving* is the participant whose save this is."""
		if self.team_size or not self.get("budget"):
			return
		old = self.cost_per_person
		self.set_budget()
		self.db_set(
			{"budget_total": self.budget_total, "cost_per_person": self.cost_per_person},
			update_modified=False,
		)
		self.follow_cost(old, saving)

	def follow_cost(self, old: float, saving: str | None = None) -> None:
		"""Move the goals that are empty or still the *old* cost per person to the new one. A goal that
		somebody typed stays."""
		new, old = flt(self.cost_per_person, 2), flt(old, 2)
		if not new or new == old or self.status in ("Completed", "Cancelled"):
			return
		for row in frappe.get_all(
			PARTICIPANT, filters={"trip": self.name}, fields=["name", "fundraising_goal"]
		):
			if flt(row.fundraising_goal, 2) in (0, old):
				# A new modified time stops an open form from writing the old goal back. The participant being
				# saved keeps theirs, so that their own save can go on.
				frappe.db.set_value(
					PARTICIPANT,
					row.name,
					"fundraising_goal",
					self.cost_per_person,
					update_modified=row.name != saving,
				)

	def warn_schedule_against_cost(self) -> None:
		"""Say so when the payments each person makes do not add up to the cost per person."""
		scheduled = sum(row.amount or 0 for row in self.get("payment_schedule") or [])
		if scheduled and self.cost_per_person and abs(scheduled - self.cost_per_person) >= 1:
			frappe.msgprint(
				frappe._(
					"The payment schedule adds up to {0} a person, but the cost per person is {1}."
				).format(
					frappe.format_value(scheduled, {"fieldtype": "Currency", "options": self.currency}),
					frappe.format_value(
						self.cost_per_person, {"fieldtype": "Currency", "options": self.currency}
					),
				),
				indicator="orange",
				alert=True,
			)

	def fill_gear(self) -> None:
		"""Fill an empty Team Gear table with the team gear on the trip's packing list."""
		if self.get("gear"):
			return
		for item in get_packing_items(self.packing_list, for_team=True):
			self.append("gear", {"item": item.item, "quantity": item.quantity or 1, "notes": item.notes})

	def get_spent(self) -> tuple[float, int]:
		"""What the Stewardship Expenses that name this trip add up to in its currency, and how many in
		another one are left out."""
		return sum_in_currency(
			frappe.get_all(EXPENSE, filters={"trip": self.name}, fields=["amount", "currency"], as_list=True),
			self.currency,
		)

	def refresh_spent(self) -> None:
		"""Store what was spent on this trip."""
		self.db_set("spent", self.get_spent()[0], update_modified=False)

	def refresh_participants(self) -> None:
		"""Work out again what each participant has raised, which is in the trip's currency."""
		for name in frappe.get_all(PARTICIPANT, filters={"trip": self.name}, pluck="name"):
			frappe.get_doc(PARTICIPANT, name).recalculate_amount_raised()

	@property
	def required(self) -> list[str]:
		"""The requirements every participant on this trip must meet, in order."""
		return [row.requirement for row in self.get("requirements") or [] if row.requirement]

	def give_requirements_to_participants(self) -> None:
		"""Add any requirement the trip asks for to each participant who does not have it yet."""
		if not self.required:
			return
		for name in frappe.get_all(PARTICIPANT, filters={"trip": self.name}, pluck="name"):
			participant = frappe.get_doc(PARTICIPANT, name)
			if participant.add_trip_requirements(self.required):
				participant.save()


def refresh_trip_spent(doc, method=None) -> None:
	"""Stewardship Expense hook: refresh Spent So Far on the expense's trip, and on its old trip if it moved."""
	for trip in {doc.trip, doc.get_value_before_save("trip")}:
		if trip and frappe.db.exists("Mit Trips", trip):
			frappe.get_doc("Mit Trips", trip).refresh_spent()


def takes_applications(status: str | None, start_date) -> bool:
	"""Whether a trip takes applications: the Web App switch is on, and the trip is Open and has not started."""
	return bool(
		frappe.db.get_single_value("Mit Configs Web App Settings", "enable_trip_applications")
		and status == "Open"
		and (not start_date or frappe.utils.getdate(start_date) > frappe.utils.getdate())
	)


# --- Trip Leaders and trip money ---------------------------------------------------------------------
# A Trip Leader records and reads the expenses of trips, in Stewardship, but not a missionary's own expenses
# (housing, family, office), which name no trip. Admins are not limited by this.


def is_trip_leader_only(user: str | None = None) -> bool:
	"""Whether *user* is a Trip Leader and not an admin, so reaches only expenses that name a trip."""
	roles = set(frappe.get_roles(user or frappe.session.user))
	return "Trip Leader" in roles and not roles & set(ADMIN_ROLES)


def trip_expense_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: for a Trip Leader, the expenses that name a trip, and their own."""
	user = user or frappe.session.user
	if not is_trip_leader_only(user):
		return ""
	return f"(ifnull(`tab{EXPENSE}`.`trip`, '') != '' or `tab{EXPENSE}`.`owner` = {frappe.db.escape(user)})"


def has_trip_expense_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a Trip Leader reaches an expense that names a trip, or one they recorded."""
	user = user or frappe.session.user
	if not is_trip_leader_only(user):
		return True
	return bool(doc.get("trip")) or doc.get("owner") == user or ptype == "create" or doc.is_new()


def require_trip_for_trip_leader(doc, method=None) -> None:
	"""Stewardship Expense validate: a Trip Leader who is not also a Missionary records only trip expenses."""
	roles = frappe.get_roles()
	if is_trip_leader_only() and "Missionary" not in roles and not doc.get("trip"):
		frappe.throw(frappe._("Choose the trip this expense is for."))
