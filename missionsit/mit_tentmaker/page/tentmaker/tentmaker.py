# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Tentmaker home, read by the shared module home island.

The work that keeps a tentmaker on the field: the jobs held and sought, which of them carry a visa, the
hours they take, the people behind them, and the skills on offer. A Tentmaker sees their own work; an
admin sees every tentmaker's (missionsit.tentmaker_scope).
"""

import frappe
from frappe import _

from missionsit import module_home as mh

JOB = "Mit Tentmaker Job"
CONTACT = "Mit Contacts Business"
SKILL = "Mit Tentmaker Skills Services"
TENTMAKER = "Mit Directory Tentmakers"

ENDING_DAYS = 90
JOB_TONE = {"Active": "green", "Seeking": "accent", "On Hold": "orange", "Ended": "gray"}
PROFICIENCY = ["Expert", "Advanced", "Intermediate", "Beginner"]


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	today = mh.today()
	active = mh.rows(JOB, {"status": "Active"}, ["name", "hours_per_week", "provides_visa"])
	seeking = mh.count(JOB, {"status": "Seeking"})
	visas = sum(1 for j in active if j.provides_visa)
	hours = sum(j.hours_per_week or 0 for j in active)

	if active:
		headline = mh.plural(
			len(active), _("1 job is holding the door open."), _("{0} jobs are holding the door open.")
		)
	elif seeking:
		headline = mh.plural(
			seeking, _("1 tentmaker is looking for work."), _("{0} tentmakers are looking for work.")
		)
	else:
		headline = _("No tentmaking work recorded. Add the job that gives you a reason to be there.")

	return mh.home(
		module="tentmaker",
		title=_("Tentmaker"),
		icon="briefcase",
		sidebar="Tentmaker",
		lede=_(
			"Part-time and full-time work a tentmaker takes abroad: employer, hours, visa, and the "
			"skills that open the door."
		),
		headline=headline,
		stats=[
			mh.stat(
				_("Active jobs"), len(active), JOB, {"status": "Active"}, hint=_("held by tentmakers now")
			),
			mh.stat(_("Seeking work"), seeking, JOB, {"status": "Seeking"}, hint=_("looking for a job")),
			mh.stat(
				_("Carry a visa"),
				visas,
				JOB,
				{"status": "Active", "provides_visa": 1},
				hint=_("of the active jobs") if active else None,
			),
			mh.stat(_("Hours a week"), hours, JOB, {"status": "Active"}, hint=_("across active jobs")),
			mh.stat(
				_("Skills offered"),
				mh.count(SKILL, {"offered_as_service": 1}),
				SKILL,
				{"offered_as_service": 1},
				hint=_("as a service to others"),
			),
		],
		actions=[
			mh.action(_("New job"), JOB, "plus", primary=True),
			mh.action(_("New business"), CONTACT, "contact"),
			mh.action(_("Add a skill"), SKILL, "wrench"),
		],
		attention_rows=[
			mh.attention(
				_("Jobs ending in the next {0} days").format(ENDING_DAYS),
				JOB,
				{"status": "Active", "end_date": ["between", [today, mh.days_ahead(ENDING_DAYS)]]},
				"calendar-clock",
			),
			mh.attention(
				_("Active jobs past their end date"),
				JOB,
				{"status": "Active", "end_date": ["<", today]},
				"calendar-x",
			),
			mh.attention(_("Jobs on hold"), JOB, {"status": "On Hold"}, "circle-pause"),
		],
		sections=[
			_jobs(),
			_countries(),
			_contacts() if frappe.has_permission(CONTACT, "read") else None,
			_skills(),
		],
	)


def _jobs() -> dict:
	found = mh.rows(
		JOB,
		{"status": ["in", ["Active", "Seeking", "On Hold"]]},
		[
			"name",
			"job_title",
			"tentmaker",
			"job_type",
			"status",
			"employer",
			"city",
			"country",
			"hours_per_week",
			"provides_visa",
			"end_date",
		],
		order_by="status asc, modified desc",
		limit=8,
	)
	names = mh.titles(TENTMAKER, "tentmaker_name", [j.tentmaker for j in found])
	order = {"Active": 0, "Seeking": 1, "On Hold": 2}
	found.sort(key=lambda j: order.get(j.status, 3))
	return mh.section(
		"list",
		"jobs",
		_("Work held and sought"),
		rows=[
			mh.row(
				j.job_title,
				JOB,
				j.name,
				meta=mh.join(
					names.get(j.tentmaker, j.tentmaker),
					j.employer,
					", ".join(x for x in (j.city, j.country) if x),
					_("{0} h a week").format(j.hours_per_week) if j.hours_per_week else "",
					_("Visa") if j.provides_visa else "",
				),
				badge=j.status,
				tone=JOB_TONE.get(j.status),
			)
			for j in found
		],
		empty=_("No jobs yet."),
		more=mh.more(_("All jobs"), JOB),
	)


def _countries() -> dict:
	return mh.section(
		"bars",
		"countries",
		_("Where the work is"),
		area="side",
		rows=mh.bar_rows(JOB, "country", {"status": ["in", ["Active", "Seeking"]]}, limit=8),
		empty=_("No active or sought jobs yet."),
		card=True,
	)


def _contacts() -> dict:
	return mh.section(
		"bars",
		"contacts",
		_("Business"),
		area="side",
		rows=mh.bar_rows(CONTACT, "contact_type"),
		total_label=_("people you work with"),
		empty=_("No business contacts yet. Employers, clients and officials you deal with belong here."),
		more=mh.more(_("All contacts"), CONTACT),
	)


def _skills() -> dict:
	found = mh.rows(
		SKILL,
		{},
		["name", "skill_name", "tentmaker", "category", "proficiency", "offered_as_service"],
		order_by="offered_as_service desc, modified desc",
		limit=8,
	)
	names = mh.titles(TENTMAKER, "tentmaker_name", [s.tentmaker for s in found])
	return mh.section(
		"list",
		"skills",
		_("Skills and services"),
		rows=[
			mh.row(
				s.skill_name,
				SKILL,
				s.name,
				meta=mh.join(
					names.get(s.tentmaker, s.tentmaker),
					_(s.category) if s.category else "",
					_(s.proficiency) if s.proficiency else "",
				),
				badge=_("Offered") if s.offered_as_service else None,
				tone="accent" if s.offered_as_service else None,
			)
			for s in found
		],
		empty=_("No skills recorded. A trade or a language can open a door a visa cannot."),
		more=mh.more(_("All skills"), SKILL),
	)
