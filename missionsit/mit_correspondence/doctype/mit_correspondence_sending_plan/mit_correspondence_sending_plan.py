# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Sending Plan: what goes out to supporters and how often, such as a prayer letter each month.

The plan finds when the last one went out from the missionary's own pieces marked sent: the latest prayer letter,
newsletter, email campaign, ready bulletin insert, postal mailing, text message or greeting card. The next one
is due one period after that, or on the First Due date when none has gone out. A daily job keeps both dates
current. The plan belongs to its missionary (missionsit.missionary_scope).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, add_months, getdate

from missionsit.mit_prayer_wall.people import check_same_missionary

PLAN = "Mit Correspondence Sending Plan"
# Each piece: its doctype, the date it went out, and what marks it sent.
PIECES = {
	"Prayer Letter": ("Mit Correspondence Prayer Letter", "letter_date", {"status": "Sent"}),
	"Newsletter": ("Mit Correspondence Newsletter", "issue_date", {"status": "Sent"}),
	"Email Campaign": ("Mit Correspondence Email Campaign", "sent_date", {"status": "Sent"}),
	"Bulletin Insert": ("Mit Correspondence Bulletin Insert", "insert_date", {"status": "Ready"}),
	"Postal Mailing": ("Mit Correspondence Postal Mailing", "mailing_date", {"status": "Sent"}),
	"Text Message": ("Mit Correspondence Text Message", "sent_on", {"status": "Sent"}),
	"Greeting Cards": ("Mit Correspondence Greeting Card", "sent_on", {"status": "Sent"}),
}
MONTHS = {"Monthly": 1, "Every Two Months": 2, "Quarterly": 3, "Twice a Year": 6, "Yearly": 12}


class MitCorrespondenceSendingPlan(Document):
	"""One kind of piece and how often it goes out."""

	def validate(self):
		check_same_missionary(
			self,
			"Mit Correspondence Mailing List",
			"mailing_list",
			_("Choose a mailing list of the same missionary."),
		)
		if self.piece != "Greeting Cards":
			self.occasion = None
		self.update(get_plan_dates(self))


def get_last_sent(plan) -> str | None:
	"""The date the latest piece of *plan* went out, from the plan's missionary's own pieces."""
	doctype, date_field, sent = PIECES[plan.piece]
	filters = {**sent, "missionary": plan.missionary, date_field: ["is", "set"]}
	if plan.piece in ("Email Campaign", "Postal Mailing", "Text Message") and plan.mailing_list:
		filters["mailing_list"] = plan.mailing_list
	if plan.piece == "Greeting Cards" and plan.occasion:
		filters["occasion"] = plan.occasion
	latest = frappe.get_all(
		doctype, filters=filters, fields=[date_field], order_by=f"{date_field} desc", limit=1
	)
	return getdate(latest[0][date_field]) if latest else None


def get_next_due(frequency: str, last_sent, start_on):
	"""One period of *frequency* after *last_sent*, or *start_on* when nothing has gone out."""
	if not last_sent:
		return getdate(start_on)
	if frequency == "Weekly":
		return add_days(last_sent, 7)
	return getdate(add_months(last_sent, MONTHS[frequency]))


def get_plan_dates(plan) -> dict:
	"""The Last Sent and Next Due dates of *plan*."""
	last_sent = get_last_sent(plan)
	return {"last_sent_on": last_sent, "next_due_on": get_next_due(plan.frequency, last_sent, plan.start_on)}


def refresh_sending_plans() -> None:
	"""Daily: bring each active plan's Last Sent and Next Due dates up to date."""
	for plan in frappe.get_all(
		PLAN,
		filters={"is_active": 1},
		fields=[
			"name",
			"piece",
			"occasion",
			"missionary",
			"mailing_list",
			"frequency",
			"start_on",
			"last_sent_on",
			"next_due_on",
		],
	):
		dates = get_plan_dates(plan)
		if dates != {"last_sent_on": plan.last_sent_on, "next_due_on": plan.next_due_on}:
			frappe.db.set_value(PLAN, plan.name, dates, update_modified=False)
