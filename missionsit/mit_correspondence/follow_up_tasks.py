# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Follow-up tasks: the Ministry Tasks that the scheduler adds each morning, so that no supporter is forgotten.

- A card for a birthday and for an anniversary, three days before it.
- A call to a supporter who gave before and has given nothing for 90 days. One who gives every quarter or year
  has 90 days from the day their next gift was due. A lapse of more than a year ago gets no task.

Each task is made once, whether it is still open, done or cancelled, and none is made for a supporter marked
Do Not Contact. The Correspondence settings turn each kind off, and change the 90 days.
"""

from collections.abc import Iterator
from datetime import date

import frappe
from frappe import _
from frappe.utils import add_days, add_months, add_years, formatdate, getdate

from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_overview.page.overview.overview import CARD_LEAD_DAYS, _next_occurrence, get_card_task

SUPPORTER = "Mit Contacts Supporter"
TASK = "Mit Correspondence Ministry Task"
SETTINGS = ModuleSettings("Mit Configs Correspondence Settings")
# How long after a gift the next one is due. "No gift in 90 days" already covers a monthly one.
MONTHS_TO_NEXT_GIFT = {"Monthly": 0, "Quarterly": 3, "Annual": 12}
# A card can be planned by hand months ahead, and its occasion comes back only after a year.
CARD_COUNTS_DAYS = 180


def make_follow_up_tasks() -> None:
	"""Add the day's follow-up tasks. Run daily."""
	today = getdate()
	tasks = []
	if SETTINGS.birthday_tasks:
		tasks += get_cards("Birthday", "birthday", today)
	if SETTINGS.anniversary_tasks:
		tasks += get_cards("Anniversary", "anniversary", today)
	if SETTINGS.lapsed_tasks:
		tasks += get_calls(today)
	for task in tasks:
		try:
			frappe.get_doc(task).insert(ignore_permissions=True)
		except frappe.ValidationError:
			frappe.log_error(title=f"Follow-up task for {task['supporter']}")


def get_cards(kind: str, fieldname: str, today: date) -> Iterator[dict]:
	"""The cards to send now for the birthdays or anniversaries that are coming."""
	last_made = get_last_made(kind)
	for supporter in get_supporters(
		{fieldname: ["is", "set"], "status": ["!=", "Do Not Contact"]}, fieldname
	):
		day = _next_occurrence(supporter[fieldname], today)
		made = last_made.get(supporter.name)
		if day <= add_days(today, CARD_LEAD_DAYS) and (not made or made < add_days(today, -CARD_COUNTS_DAYS)):
			yield get_card_task(supporter, kind, day)


def get_calls(today: date) -> Iterator[dict]:
	"""A call to each supporter who stopped giving. A task made since the day they stopped, or since their last
	gift was recorded, counts as this one, also when the number of days is raised later."""
	last_made, last_gifts, months = get_last_made("Lapsed"), get_last_gifts(), get_months_to_next_gift()
	for supporter in get_supporters({"status": ["not in", ["Do Not Contact", "Lapsed"]]}):
		gift = last_gifts.get(supporter.name)
		if not gift:
			continue
		stopped_on = add_days(add_months(gift.day, months.get(supporter.name, 0)), SETTINGS.lapsed_days)
		made = last_made.get(supporter.name)
		has_call = made and (made >= stopped_on or made > getdate(gift.recorded))
		if has_call or not add_years(today, -1) <= stopped_on <= today:
			continue
		yield {
			"doctype": TASK,
			"title": _("Call {0}, who last gave on {1}").format(supporter.full_name, formatdate(gift.day)),
			"task_type": "Call",
			"tag": "Lapsed",
			"supporter": supporter.name,
			"missionary": supporter.missionary,
			"due_date": today,
			"status": "Open",
			"priority": "Medium",
		}


def get_supporters(filters: dict, *fields: str) -> list:
	return frappe.get_all(SUPPORTER, filters=filters, fields=["name", "full_name", "missionary", *fields])


def get_last_made(tag: str) -> dict[str, date]:
	"""The day each supporter last got a task with *tag*."""
	made = frappe.get_all(
		TASK,
		filters={"tag": tag, "supporter": ["is", "set"]},
		fields=["supporter", {"MAX": "creation", "as": "made"}],
		group_by="supporter",
		order_by=None,
	)
	return {task.supporter: getdate(task.made) for task in made}


def get_last_gifts() -> dict[str, dict]:
	"""The day of each supporter's last gift, to any missionary and in any currency, and when they last had one
	recorded."""
	gifts = frappe.get_all(
		"Mit Stewardship Donation",
		fields=["supporter", {"MAX": "donation_date", "as": "day"}, {"MAX": "creation", "as": "recorded"}],
		group_by="supporter",
		order_by=None,
	)
	return {gift.supporter: gift for gift in gifts}


def get_months_to_next_gift() -> dict[str, int]:
	"""How many months lie between the gifts of each supporter who pledged, or who gives on a schedule."""
	months = {}
	for doctype, status in (
		("Mit Stewardship Pledge", "Giving"),
		("Mit Stewardship Recurring Donation", "Active"),
	):
		filters = {"status": status, "frequency": ["in", list(MONTHS_TO_NEXT_GIFT)]}
		for row in frappe.get_all(doctype, filters=filters, fields=["supporter", "frequency"]):
			own = MONTHS_TO_NEXT_GIFT[row.frequency]
			months[row.supporter] = min(own, months.get(row.supporter, own))
	return months
