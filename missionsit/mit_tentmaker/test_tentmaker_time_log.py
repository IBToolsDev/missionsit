# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the time log and the Tentmaker home: one log a week under its Monday, the totals and the
ministry share, who may read a log, the hours and safety sections, the week not logged, and the menu's three
groups."""

import json
import os
from datetime import date

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from missionsit.mit_tentmaker.doctype.mit_tentmaker_time_log.mit_tentmaker_time_log import get_week_start
from missionsit.mit_tentmaker.page.tentmaker import tentmaker as home
from missionsit.mit_tentmaker.test_tentmaker_records import make_tentmaker
from missionsit.test_tentmaker_scope import make

TIME_LOG = "Mit Tentmaker Time Log"
MENU = os.path.join(os.path.dirname(__file__), "sidebar", "mit_tentmaker", "mit_tentmaker.json")


def section(key: str) -> dict | None:
	return next((s for s in home.get_home()["sections"] if s and s["key"] == key), None)


class TestTentmakerTimeLog(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_week_is_saved_under_its_monday_once(self):
		self.assertEqual(get_week_start("2026-12-24"), date(2026, 12, 21))
		self.assertEqual(get_week_start("2026-12-21"), date(2026, 12, 21))
		_, tentmaker, job = make_tentmaker("log-week")
		log = make({"doctype": TIME_LOG, "tentmaker": tentmaker, "week_start_date": "2026-12-24", "job": job})
		self.assertEqual(getdate(log.week_start_date), date(2026, 12, 21))
		with self.assertRaises(frappe.ValidationError):
			make({"doctype": TIME_LOG, "tentmaker": tentmaker, "week_start_date": "2026-12-26"})

	def test_totals_share_and_limits(self):
		_, tentmaker, _ = make_tentmaker("log-totals")
		log = make(
			{
				"doctype": TIME_LOG,
				"tentmaker": tentmaker,
				"week_start_date": "2026-11-02",
				"job_hours": 30,
				"ministry_hours": 10,
				"language_hours": 5,
				"other_hours": 2.5,
			}
		)
		self.assertEqual((log.total_hours, log.ministry_share), (47.5, 25))
		with self.assertRaises(frappe.ValidationError):
			make(
				{
					"doctype": TIME_LOG,
					"tentmaker": tentmaker,
					"week_start_date": "2026-11-09",
					"job_hours": 169,
				}
			)

	def test_log_is_kept_to_its_tentmaker_and_job(self):
		user, tentmaker, _ = make_tentmaker("log-mine")
		other_user, _, other_job = make_tentmaker("log-theirs")
		with self.assertRaises(frappe.PermissionError):
			make(
				{
					"doctype": TIME_LOG,
					"tentmaker": tentmaker,
					"week_start_date": "2026-10-05",
					"job": other_job,
				}
			)
		frappe.set_user(user)
		name = (
			frappe.get_doc({"doctype": TIME_LOG, "week_start_date": "2026-10-12", "job_hours": 8})
			.insert()
			.name
		)
		self.assertEqual(frappe.db.get_value(TIME_LOG, name, "tentmaker"), tentmaker)
		frappe.set_user(other_user)
		self.assertNotIn(name, frappe.get_list(TIME_LOG, pluck="name"))
		self.assertFalse(frappe.has_permission(TIME_LOG, "read", name))

	def test_home_adds_up_the_hours_and_flags_last_week(self):
		user, tentmaker, job = make_tentmaker("log-home")
		frappe.db.set_value("Mit Tentmaker Job", job, "status", "Active")
		make(
			{
				"doctype": TIME_LOG,
				"tentmaker": tentmaker,
				"week_start_date": add_days(today(), -14),
				"job_hours": 30,
				"ministry_hours": 10,
			}
		)
		make(
			{
				"doctype": "Mit Tentmaker Security Plan",
				"tentmaker": tentmaker,
				"plan_name": "Log plan",
				"status": "Active",
				"next_review_date": add_days(today(), -1),
			}
		)
		frappe.set_user(user)
		hours = {r["label"]: r["value"] for r in section("hours")["rows"]}
		self.assertEqual((hours["At the job"], hours["In ministry"]), (30, 10))
		self.assertIn("25%", section("hours")["note"])
		plan = next(r for r in section("safety")["rows"] if r["title"] == "Log plan")
		self.assertEqual(plan["badge"], "Review due")
		missing = next(r for r in home.get_attention() if r and r["label"] == "No time logged last week")
		self.assertEqual(missing["filters"]["name"][1], [tentmaker])
		make(
			{
				"doctype": TIME_LOG,
				"tentmaker": tentmaker,
				"week_start_date": add_days(today(), -7),
				"job_hours": 20,
			}
		)
		missing = next(r for r in home.get_attention() if r and r["label"] == "No time logged last week")
		self.assertEqual(missing["count"], 0)

	def test_home_adds_up_four_full_weeks(self):
		user, tentmaker, _ = make_tentmaker("log-four-weeks")
		monday = get_week_start(today())
		for weeks_ago in range(6):
			make(
				{
					"doctype": TIME_LOG,
					"tentmaker": tentmaker,
					"week_start_date": add_days(monday, -7 * weeks_ago),
					"job_hours": 10,
				}
			)
		frappe.set_user(user)
		(row,) = section("hours")["rows"]
		self.assertEqual(row["value"], 40)
		self.assertEqual(len(frappe.get_list(TIME_LOG, filters=row["filters"])), 4)

	def test_menu_groups_the_lists_in_three(self):
		with open(MENU) as f:
			items = json.load(f)["items"]
		groups, current = {}, None
		for item in items:
			if item["type"] == "Section Break":
				current = groups.setdefault(item["label"], [])
			elif item["type"] == "Link" and current is not None:
				current.append(item)
		self.assertEqual(list(groups), ["The Work", "Getting Hired", "Staying on the Field"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		self.assertIn("Time Log", [link["label"] for link in groups["Staying on the Field"]])
		icons = [link["icon"] for links in groups.values() for link in links]
		self.assertEqual(len(icons), len(set(icons)))
