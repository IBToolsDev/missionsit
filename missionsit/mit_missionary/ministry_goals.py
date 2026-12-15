# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Ministry goals: what a missionary's field reports add up to in a year, against the goals they set.

A goal names one field report figure, such as Baptisms, and a year. Its Achieved is the total of that
figure over the missionary's field reports dated in that year, drafts included. A field report keeps
the goals up to date when it is saved or deleted.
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


def get_achieved(missionary: str, year: int, measure: str, leaving: str | None = None) -> int:
	"""The total of *measure* over *missionary*'s field reports dated in *year*, without the report
	*leaving*, which is being deleted."""
	field = MEASURE_FIELDS.get(measure)
	if not (missionary and year and field):
		return 0
	filters = {"missionary": missionary, "report_date": ["between", [f"{year}-01-01", f"{year}-12-31"]]}
	if leaving:
		filters["name"] = ["!=", leaving]
	values = frappe.get_all(FIELD_REPORT, filters=filters, pluck=field)
	return sum(v or 0 for v in values)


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
