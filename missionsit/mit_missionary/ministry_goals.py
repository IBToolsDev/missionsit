# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Ministry goals: what a missionary's field reports add up to in a year, against the goals they set.

A goal names one field report figure, such as Baptisms, and a year. Its Achieved is the total of that
figure over the missionary's field reports dated in that year, drafts included. The same time is counted
once: see get_counted. A field report keeps the goals up to date when it is saved or deleted.
"""

import frappe
from frappe.utils import getdate

GOAL = "Mit Missionary Ministry Goal"
FIELD_REPORT = "Mit Missionary Field Report"
# Each Measure a goal can name, and the field report figure it adds up.
MEASURE_FIELDS = {
	"Salvations": "salvations",
	"Baptisms": "baptisms",
	"Services Held": "services_held",
	"Bible Studies": "bible_studies",
	"People Discipled": "people_discipled",
	"Churches Planted": "churches_planted",
}
# What get_counted reads from a report.
PERIOD_FIELDS = ("missionary", "report_date", "period")


def get_achieved(missionary: str, year: int, measure: str, leaving: str | None = None) -> int:
	"""The total of *measure* over *missionary*'s field reports dated in *year*, without the report
	*leaving*, which is being deleted."""
	field = MEASURE_FIELDS.get(measure)
	if not (missionary and year and field):
		return 0
	filters = {"missionary": missionary, "report_date": ["between", [f"{year}-01-01", f"{year}-12-31"]]}
	if leaving:
		filters["name"] = ["!=", leaving]
	reports = frappe.get_all(FIELD_REPORT, filters=filters, fields=[*PERIOD_FIELDS, field])
	return sum(report.get(field) or 0 for report in get_counted(reports))


def get_counted(reports: list) -> list:
	"""The *reports*, each with PERIOD_FIELDS, whose figures to add up. Shorter periods win: a Quarterly
	report is left out when a Monthly one of its missionary is dated in the same quarter, and an Annual one
	when a Monthly or Quarterly one is dated in the same year."""
	months, shorter = set(), set()
	for report in reports:
		period, year, quarter = _period(report)
		if period == "Monthly":
			months.add((report.missionary, year, quarter))
		if period != "Annual":
			shorter.add((report.missionary, year))
	counted = []
	for report in reports:
		period, year, quarter = _period(report)
		if period == "Quarterly" and (report.missionary, year, quarter) in months:
			continue
		if period == "Annual" and (report.missionary, year) in shorter:
			continue
		counted.append(report)
	return counted


def _period(report) -> tuple[str, int, int]:
	date = getdate(report.report_date)
	return report.period or "Monthly", date.year, (date.month - 1) // 3


def refresh_goals(report, is_leaving: bool = False) -> None:
	"""Update the goals that *report* counts toward, before and after a change of its missionary or
	date. *is_leaving* leaves the report out, for when it is being deleted."""
	leaving = report.name if is_leaving else None
	keys = {_key(report)}
	before = report.get_doc_before_save()
	if before:
		keys.add(_key(before))
	for missionary, year in keys:
		if not (missionary and year):
			continue
		for goal in frappe.get_all(
			GOAL, filters={"missionary": missionary, "year": year}, fields=["name", "measure"]
		):
			frappe.db.set_value(
				GOAL, goal.name, "achieved", get_achieved(missionary, year, goal.measure, leaving)
			)


def _key(report) -> tuple[str | None, int | None]:
	return report.missionary, getdate(report.report_date).year if report.report_date else None
