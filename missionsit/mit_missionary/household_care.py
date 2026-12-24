# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The missionary's household and care on the Missionary home: the Family section, the next member care
check-in, and the health profiles and check-ins in Waiting on you.

Health profiles and check-ins are private. Every read here goes through the reader's permissions, so a
reader who may not see them gets nothing about them, not even a count. There is one exception: a missionary's
home shows them the date, and nothing else, of their own next check-in, because the meeting is with them.
"""

import frappe
from frappe import _
from frappe.utils import add_days

from missionsit import module_home as mh

MISSIONARY = "Mit Directory Missionaries"
HOUSEHOLD = "Mit Missionary Household"
VACCINATION = "Mit Missionary Vaccination"
HEALTH = "Mit Missionary Health Profile"
CHECK_IN = "Mit Missionary Member Care Check-in"
# A health profile is reviewed once a year.
REVIEW_DAYS = 365
FAMILY_ROWS = 8


def get_care_attention(scope: dict) -> list:
	"""Check-ins and health profiles to act on. Only a missionary's latest check-in counts. Member Care looks
	after every missionary, also when they are a missionary too."""
	if "Member Care" in frappe.get_roles():
		scope = {}
	latest = {**scope, "has_later_check_in": 0}
	today = mh.today()
	return [
		mh.attention(
			_("Member care check-ins with someone in crisis"),
			CHECK_IN,
			{**latest, "is_in_crisis": 1},
			"siren",
		),
		mh.attention(
			_("Member care check-ins overdue"),
			CHECK_IN,
			{**latest, "next_check_in_date": mh.before(today)},
			"heart-pulse",
		),
		mh.attention(
			_("Health profiles not reviewed in a year"),
			HEALTH,
			{**scope, "reviewed_on": mh.before(add_days(today, -REVIEW_DAYS))},
			"clipboard-plus",
		),
	]


def get_next_check_in_row(missionary: str) -> dict | None:
	"""The next member care check-in of *missionary*, who is the reader, as a row of their record card, or
	None when the reader may not read check-ins. The date comes from the latest check-in whoever wrote it, and
	the row opens it only when the reader may."""
	if not mh.can_read(CHECK_IN):
		return None
	latest = frappe.get_all(
		CHECK_IN,
		filters={"missionary": missionary, "has_later_check_in": 0},
		fields=["name", "next_check_in_date"],
		limit=1,
	)
	date = latest[0].next_check_in_date if latest else None
	name = latest[0].name if latest and frappe.has_permission(CHECK_IN, doc=latest[0].name) else None
	title = frappe.format(date, {"fieldtype": "Date"}) if date else _("Not set")
	return mh.row(title, CHECK_IN, name, meta=_("Next member care check-in"))


def get_family_section(scope: dict, show_missionary: bool) -> dict:
	"""Household members, each with their next booster and whether they have a health profile."""
	members = mh.rows(
		HOUSEHOLD,
		scope,
		["name", "member_name", "relationship", "schooling", "missionary"],
		order_by="missionary asc, member_name asc",
		limit=FAMILY_ROWS,
	)
	names = [m.name for m in members]
	boosters = _get_next_boosters(names)
	profiles = _get_profiles(names)
	missionaries = mh.titles(MISSIONARY, "missionary_name", [m.missionary for m in members])
	return mh.section(
		"list",
		"family",
		_("Family"),
		area="side",
		rows=[
			mh.row(
				m.member_name,
				HOUSEHOLD,
				m.name,
				meta=mh.join(
					missionaries.get(m.missionary) if show_missionary else None,
					_(m.relationship) if m.relationship else None,
					m.schooling,
					boosters.get(m.name),
					_("No health profile yet") if profiles is not None and m.name not in profiles else None,
				),
			)
			for m in members
		],
		empty=_("No household members yet. Add a spouse or children under Household."),
		more=mh.more(_("All household members"), HOUSEHOLD, scope),
	)


def _get_next_boosters(members: list[str]) -> dict[str, str]:
	"""Each of *members*' soonest booster not given yet, as a line of text."""
	if not members:
		return {}
	found = mh.rows(
		VACCINATION,
		{"household_member": ["in", members], "is_booster_done": 0, "booster_due_date": ["is", "set"]},
		["household_member", "vaccine", "booster_due_date"],
		order_by="booster_due_date asc",
	)
	boosters = {}
	for r in found:
		boosters.setdefault(
			r.household_member,
			_("{0} booster due {1}").format(
				_(r.vaccine), frappe.format(r.booster_due_date, {"fieldtype": "Date"})
			),
		)
	return boosters


def _get_profiles(members: list[str]) -> set[str] | None:
	"""The *members* with a health profile, or None when the reader may not read health profiles."""
	if not mh.can_read(HEALTH):
		return None
	if not members:
		return set()
	found = mh.rows(HEALTH, {"household_member": ["in", members]}, ["household_member"])
	return {r.household_member for r in found}
