# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Tentmaker home, read by the shared module home island.

The work that keeps a tentmaker on the field: the jobs held and the applications out, the permits that let
them stay, the contracts and income the work brings, and the dates that must not slip (permit renewals,
credentials running out, tax returns, interviews), where the hours of the last four weeks went, and the
security plans and reports. A Tentmaker sees their own work, and an admin that of the
tentmakers in their reach (missionsit.tentmaker_scope).
"""

from collections import Counter

import frappe
from frappe import _, _lt
from frappe.utils import getdate

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.tentmaker_scope import ask_for_own_tentmaker, tentmaker_for

JOB = "Mit Tentmaker Job"
APPLICATION = "Mit Tentmaker Job Application"
PERMIT = "Mit Tentmaker Work Permit"
CREDENTIAL = "Mit Tentmaker Credential"
CONTRACT = "Mit Tentmaker Contract"
INCOME = "Mit Tentmaker Income"
TAX = "Mit Tentmaker Tax Filing"
SECURITY = "Mit Tentmaker Security Plan"
SKILL = "Mit Tentmaker Skills Services"
TENTMAKER = "Mit Directory Tentmakers"
TIME_LOG = "Mit Tentmaker Time Log"
REPORT = "Mit Tentmaker Report"
# The weeks the hours section adds up.
HOUR_WEEKS = 4
HOUR_FIELDS = (
	("job_hours", _lt("At the job"), "#2d4e9c"),
	("ministry_hours", _lt("In ministry"), "#3e7a5c"),
	("language_hours", _lt("Language study"), "#a8741c"),
	("other_hours", _lt("Other work"), "#9ca3af"),
)
SECURITY_TONE = {"Draft": "orange", "Active": "green", "Under Review": "orange", "Retired": "gray"}

SETTINGS = ModuleSettings("Mit Configs Tentmaker Settings")
OPEN_APPLICATION = ["Preparing", "Applied", "Interview", "Offer"]
JOB_TONE = {"Active": "green", "Seeking": "accent", "On Hold": "orange", "Ended": "gray"}
APPLICATION_TONE = {"Preparing": "gray", "Applied": "accent", "Interview": "orange", "Offer": "green"}
# Dates that must not slip: (doctype, date field, title field, filters, icon, kind).
COMING_UP = (
	(PERMIT, "renew_by_date", "permit_type", {"status": "Active"}, "stamp", "Renew the permit"),
	(
		CREDENTIAL,
		"expiry_date",
		"credential_name",
		{"status": "Active"},
		"graduation-cap",
		"Credential runs out",
	),
	(
		TAX,
		"due_date",
		"filing_name",
		{"status": ["in", ["Not Started", "Gathering"]]},
		"receipt",
		"Tax return due",
	),
	(APPLICATION, "interview_date", "position", {"status": "Interview"}, "messages-square", "Interview"),
	(JOB, "end_date", "job_title", {"status": "Active"}, "calendar-clock", "Job ends"),
)


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	active = mh.count(JOB, {"status": "Active"})
	applications = mh.count(APPLICATION, {"status": ["in", OPEN_APPLICATION]})
	permits = mh.rows(PERMIT, {"status": "Active"}, ["name", "expiry_date"], order_by="expiry_date asc")
	earned_filters = {"income_date": [">=", mh.days_ago(SETTINGS.income_days)]}
	earned = mh.rows(INCOME, earned_filters, ["name", "amount", "currency"])
	must_start = tentmaker_for(frappe.session.user) == ""

	if must_start:
		headline = ask_for_own_tentmaker()
	elif active:
		headline = mh.plural(
			active, _("1 job is holding the door open."), _("{0} jobs are holding the door open.")
		)
	elif applications:
		headline = mh.plural(
			applications,
			_("1 application is waiting on an answer."),
			_("{0} applications are waiting on an answer."),
		)
	else:
		headline = _("No tentmaking work recorded. Add the job that gives you a reason to be there.")

	return mh.home(
		module="tentmaker",
		title=_("Tentmaker"),
		icon="briefcase",
		sidebar="Tentmaker",
		lede=_(
			"The work that keeps a tentmaker on the field: jobs, resumes, permits, credentials, "
			"contracts, companies, income and taxes."
		),
		headline=headline,
		headline_reads=JOB,
		stats=[
			mh.stat(_("Active jobs"), active, JOB, {"status": "Active"}, hint=_("holding the door open")),
			mh.stat(
				_("Applications out"),
				applications,
				APPLICATION,
				{"status": ["in", OPEN_APPLICATION]},
				hint=_("waiting on an answer"),
			),
			mh.stat(
				_("Permits in force"),
				len(permits),
				PERMIT,
				{"status": "Active"},
				hint=_permit_hint(permits),
			),
			mh.money_stat(
				_("Earned"),
				[(r.amount, r.currency) for r in earned],
				INCOME,
				earned_filters,
				hint=_("in the last {0} days").format(SETTINGS.income_days),
			),
			mh.stat(
				_("Active contracts"),
				mh.count(CONTRACT, {"status": "Active"}),
				CONTRACT,
				{"status": "Active"},
				hint=_("paid work for clients"),
			),
		],
		actions=[mh.action(_("Create your record"), TENTMAKER, "user-round", primary=True)]
		if must_start
		else [
			mh.action(_("New job"), JOB, "plus", primary=True),
			mh.action(_("Apply for a job"), APPLICATION, "send"),
			mh.action(_("Record income"), INCOME, "banknote"),
		],
		attention_rows=get_attention(),
		sections=[
			_jobs(),
			_coming_up(),
			_applications(),
			_income(),
			_hours(),
			_safety(),
			_countries(),
			_skills(),
		],
	)


def get_attention() -> list:
	"""The work waiting on the reader in Tentmaker, for this home and the Overview."""
	today = mh.today()
	return [
		mh.attention(
			_("Work permits to renew now"),
			PERMIT,
			{"status": "Active", "renew_by_date": mh.on_or_before(today)},
			"stamp",
		),
		mh.attention(
			_("Credentials running out in the next {0} days").format(SETTINGS.ending_days),
			CREDENTIAL,
			{
				"status": "Active",
				"expiry_date": ["between", [today, mh.days_ahead(SETTINGS.ending_days)]],
			},
			"graduation-cap",
		),
		mh.attention(
			_("Tax returns due in the next {0} days").format(SETTINGS.tax_days),
			TAX,
			{
				"status": ["in", ["Not Started", "Gathering"]],
				"due_date": mh.on_or_before(mh.days_ahead(SETTINGS.tax_days)),
			},
			"receipt",
		),
		mh.attention(
			_("Applications past their answer date"),
			APPLICATION,
			{"status": ["in", OPEN_APPLICATION], "answer_by_date": mh.before(today)},
			"send",
		),
		mh.attention(
			_("Jobs ending in the next {0} days").format(SETTINGS.ending_days),
			JOB,
			{"status": "Active", "end_date": ["between", [today, mh.days_ahead(SETTINGS.ending_days)]]},
			"calendar-clock",
		),
		mh.attention(
			_("Active jobs past their end date"),
			JOB,
			{"status": "Active", "end_date": mh.before(today)},
			"calendar-x",
		),
		_not_logged(),
		mh.attention(
			_("Security plans past their review"),
			SECURITY,
			{"status": "Active", "next_review_date": mh.before(today)},
			"shield",
		),
	]


def _permit_hint(permits) -> str:
	"""When the first permit in force expires, or what a permit is for when none has a date."""
	dated = [p for p in permits if p.expiry_date]
	if not dated:
		return _("to live and work there")
	return _("the first expires {0}").format(frappe.utils.format_date(dated[0].expiry_date, "d MMM yyyy"))


def _jobs() -> dict:
	found = mh.rows(
		JOB,
		{"status": ["in", ["Active", "Seeking", "On Hold"]]},
		[
			"name",
			"job_title",
			"tentmaker",
			"status",
			"employer",
			"city",
			"country",
			"hours_per_week",
			"provides_visa",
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
				badge=_(j.status),
				tone=JOB_TONE.get(j.status),
			)
			for j in found
		],
		empty=_("No jobs yet."),
		more=mh.more(_("All jobs"), JOB),
	)


def _coming_up() -> dict:
	"""Renewals, expiries, tax returns, interviews and job ends in the next 90 days, and any already past."""
	until = mh.days_ahead(SETTINGS.ending_days)
	found = []
	for doctype, field, title_field, filters, icon, kind in COMING_UP:
		for r in mh.rows(
			doctype, {**filters, field: mh.on_or_before(until)}, ["name", field, title_field, "tentmaker"]
		):
			title = _(r[title_field]) if doctype == PERMIT else r[title_field]
			found.append((getdate(r[field]), doctype, r, title, icon, kind))
	found.sort(key=lambda f: (f[0], f[1]))
	names = mh.titles(TENTMAKER, "tentmaker_name", [f[2].tentmaker for f in found])
	return mh.section(
		"days",
		"coming_up",
		_("Coming up"),
		reads=tuple(kind[0] for kind in COMING_UP),
		note=_("Dates in the next {0} days, and any already past.").format(SETTINGS.ending_days),
		rows=[
			{
				"date": mh.iso(date),
				"title": title,
				"meta": mh.join(_(kind), names.get(r.tentmaker, r.tentmaker)),
				"icon": icon,
				"doctype": doctype,
				"name": r.name,
			}
			for date, doctype, r, title, icon, kind in found[:12]
		],
		empty=_("Nothing comes due in the next {0} days.").format(SETTINGS.ending_days),
	)


def _applications() -> dict:
	found = mh.rows(
		APPLICATION,
		{"status": ["in", OPEN_APPLICATION]},
		["name", "position", "employer", "tentmaker", "status", "answer_by_date", "would_give_visa"],
		order_by="answer_by_date asc",
		limit=6,
	)
	names = mh.titles(TENTMAKER, "tentmaker_name", [a.tentmaker for a in found])
	return mh.section(
		"list",
		"applications",
		_("Applications out"),
		area="side",
		rows=[
			mh.row(
				a.position,
				APPLICATION,
				a.name,
				meta=mh.join(
					names.get(a.tentmaker, a.tentmaker), a.employer, _("Visa") if a.would_give_visa else ""
				),
				badge=_(a.status),
				tone=APPLICATION_TONE.get(a.status),
				date=mh.iso(a.answer_by_date),
			)
			for a in found
		],
		empty=_("No applications out."),
		more=mh.more(_("All applications"), APPLICATION),
	)


def _income() -> dict:
	months = mh.month_keys()
	found = mh.rows(INCOME, {"income_date": [">=", months[0]]}, ["name", "income_date", "amount", "currency"])
	currency = _main_currency(found)
	found_amounts = [(r.amount, r.currency) for r in found]
	left_out = mh.sum_in_currency(found_amounts, currency)[1]
	counted = [r for r in found if (r.currency or currency) == currency]
	return mh.section(
		"chart",
		"income",
		_("Earned each month"),
		area="full",
		reads=INCOME,
		labels=mh.month_labels(months),
		values=mh.by_month(counted, "income_date", months, lambda r: r.amount or 0),
		type="bar",
		money=True,
		currency=currency,
		total_label=mh.join(_("earned in the last 12 months"), mh.left_out_text(left_out)),
		empty=_("No income recorded in the last 12 months."),
	)


def _main_currency(records) -> str | None:
	"""The currency that most of *records* are in, and the site's own when they are even. A chart has one
	scale, so it shows one currency."""
	site_currency = frappe.db.get_default("currency")
	found = Counter(r.currency or site_currency for r in records)
	return max(found, key=lambda c: (found[c], c == site_currency), default=site_currency)


def _countries() -> dict:
	return mh.section(
		"bars",
		"countries",
		_("Where the work is"),
		area="side",
		reads=JOB,
		rows=mh.bar_rows(JOB, "country", {"status": ["in", ["Active", "Seeking"]]}, limit=8),
		empty=_("No active or sought jobs yet."),
		card=True,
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
		area="side",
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


def _last_monday():
	"""The Monday of last week."""
	today = mh.today()
	return frappe.utils.add_days(today, -today.weekday() - 7)


def _not_logged() -> dict | None:
	"""Tentmakers with an active job and no time log for last week."""
	if not mh.can_read(TIME_LOG) or not mh.can_read(JOB):
		return None
	working = {r.tentmaker for r in mh.rows(JOB, {"status": "Active"}, ["name", "tentmaker"]) if r.tentmaker}
	logged = {
		r.tentmaker
		for r in mh.rows(TIME_LOG, {"week_start_date": _last_monday()}, ["name", "tentmaker"])
		if r.tentmaker
	}
	missing = sorted(working - logged)
	return {
		"label": _("No time logged last week"),
		"doctype": TENTMAKER,
		"filters": {"name": ["in", missing]} if missing else {},
		"icon": "clock",
		"count": len(missing),
	}


def _hours() -> dict | None:
	"""Where the hours of the last four weeks went, with the share given to ministry."""
	if not mh.can_read(TIME_LOG):
		return None
	# Full weeks only: the running week would make a fifth.
	since = frappe.utils.add_days(_last_monday(), -7 * (HOUR_WEEKS - 1))
	filters = {"week_start_date": ["between", [since, _last_monday()]]}
	found = mh.rows(TIME_LOG, filters, ["name", *(field for field, _label, _color in HOUR_FIELDS)])
	totals = {field: sum(r.get(field) or 0 for r in found) for field, _label, _color in HOUR_FIELDS}
	shared = totals["job_hours"] + totals["ministry_hours"]
	return mh.section(
		"bars",
		"hours",
		_("Where the hours went"),
		area="side",
		note=_("{0}% of job and ministry hours went to ministry.").format(
			round(100 * totals["ministry_hours"] / shared)
		)
		if shared
		else None,
		rows=[
			{
				"label": str(label),
				"value": round(totals[field], 1),
				"color": color,
				"doctype": TIME_LOG,
				"filters": filters,
			}
			for field, label, color in HOUR_FIELDS
			if totals[field]
		],
		total_label=_("hours in the last {0} weeks").format(HOUR_WEEKS),
		empty=_("No hours logged in the last {0} weeks. Log a week to see where the time goes.").format(
			HOUR_WEEKS
		),
		card=True,
	)


def _safety() -> dict:
	"""The security plans in use, then the latest reports."""
	plans = mh.rows(
		SECURITY,
		{"status": ["!=", "Retired"]},
		["name", "plan_name", "country", "risk_level", "status", "next_review_date"],
		order_by="next_review_date asc",
		limit=4,
	)
	reports = mh.rows(
		REPORT,
		{},
		["name", "report_name", "period", "status", "report_date"],
		order_by="report_date desc",
		limit=3,
	)
	today = mh.today()
	return mh.section(
		"list",
		"safety",
		_("Security plans and reports"),
		area="side",
		reads=(SECURITY, REPORT),
		rows=[
			mh.row(
				r.plan_name,
				SECURITY,
				r.name,
				meta=mh.join(
					_("Security plan"),
					r.country,
					_("Risk: {0}").format(_(r.risk_level)) if r.risk_level else "",
				),
				badge=_("Review due")
				if r.next_review_date and frappe.utils.getdate(r.next_review_date) < today
				else _(r.status),
				tone="red"
				if r.next_review_date and frappe.utils.getdate(r.next_review_date) < today
				else SECURITY_TONE.get(r.status),
				date=mh.iso(r.next_review_date),
			)
			for r in plans
		]
		+ [
			mh.row(
				r.report_name,
				REPORT,
				r.name,
				meta=mh.join(_("Report"), _(r.period) if r.period else ""),
				badge=_(r.status) if r.status else None,
				tone="orange" if r.status == "Draft" else "green",
				date=mh.iso(r.report_date),
			)
			for r in reports
		],
		empty=_("No security plan or report yet. Write a security plan before you go."),
	)
