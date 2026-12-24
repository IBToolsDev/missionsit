# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the furlough lists: each record takes its furlough's missionary, a missionary reaches only their
own furloughs and records, a checklist follows its ticked tasks, and the next term plan prints."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.api.portal import get_records
from missionsit.mit_configs.editor import renderer
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.patches import title_furloughs

FURLOUGH = "Mit Furlough"
HOUSING = "Mit Furlough Housing"


def make_furlough(key: str) -> tuple[str, str, str]:
	"""A missionary's user, their record and a furlough made for them by an admin."""
	user, missionary = make_missionary(f"furlough-{key}")
	furlough = make(
		{
			"doctype": FURLOUGH,
			"missionary": missionary,
			"status": "Planned",
			"start_date": today(),
			"end_date": add_days(today(), 90),
		}
	).name
	return user, missionary, furlough


class TestFurloughRecords(IntegrationTestCase):
	def test_record_takes_its_furloughs_missionary(self):
		_, missionary, furlough = make_furlough("takes")
		_, other, _ = make_furlough("takes-other")
		housing = make(
			{"doctype": HOUSING, "furlough": furlough, "place_name": "Mission house", "missionary": other}
		)
		self.assertEqual(housing.missionary, missionary)

	def test_a_record_shows_whose_furlough_it_is_and_when(self):
		_, missionary, furlough = make_furlough("titled")
		title = "Titled Tychicus 06/2026"
		frappe.db.set_value("Mit Directory Missionaries", missionary, "missionary_name", "Titled Tychicus")
		doc = frappe.get_doc(FURLOUGH, furlough)
		doc.start_date = "2026-06-15"
		doc.save()
		housing = make({"doctype": HOUSING, "furlough": furlough, "place_name": "Titled house"})
		(row,) = get_records(HOUSING, search="Titled house")["rows"]
		self.assertEqual((row["name"], row["furlough"]), (housing.name, title))

		doc.db_set("furlough_title", None)
		title_furloughs.execute()
		self.assertEqual(doc.reload().get_title(), title)

	def test_missionary_reaches_only_their_own_furloughs_and_records(self):
		user, _, mine = make_furlough("mine")
		_, _, theirs = make_furlough("theirs")
		my_house = make({"doctype": HOUSING, "furlough": mine, "place_name": "My house"})
		their_house = make({"doctype": HOUSING, "furlough": theirs, "place_name": "Their house"})
		frappe.set_user(user)
		try:
			self.assertIn(mine, frappe.get_list(FURLOUGH, pluck="name"))
			self.assertNotIn(theirs, frappe.get_list(FURLOUGH, pluck="name"))
			seen = frappe.get_list(HOUSING, pluck="name")
			self.assertIn(my_house.name, seen)
			self.assertNotIn(their_house.name, seen)
			with self.assertRaises(frappe.PermissionError):
				make({"doctype": HOUSING, "furlough": theirs, "place_name": "Planted"})
		finally:
			frappe.set_user("Administrator")

	def test_checklist_follows_its_ticked_tasks(self):
		_, _, furlough = make_furlough("checklist")
		checklist = make(
			{
				"doctype": "Mit Furlough Checklist",
				"furlough": furlough,
				"checklist_name": "Before going back",
				"stage": "Before Going Back",
				"items": [{"task": "Book flights", "is_done": 1}, {"task": "Pack"}],
			}
		)
		self.assertEqual((checklist.progress, checklist.status), (50, "Open"))
		self.assertEqual(str(checklist.items[0].done_on), today())
		checklist.items[1].is_done = 1
		checklist.save()
		self.assertEqual((checklist.progress, checklist.status), (100, "Done"))
		checklist.items[0].is_done = 0
		checklist.save()
		self.assertIsNone(checklist.items[0].done_on)

	def test_dates_and_the_filled_in_fields(self):
		_, _, furlough = make_furlough("fields")
		with self.assertRaises(frappe.ValidationError):
			make(
				{
					"doctype": HOUSING,
					"furlough": furlough,
					"place_name": "Backwards",
					"move_in_date": today(),
					"move_out_date": add_days(today(), -1),
				}
			)
		travel = make(
			{
				"doctype": "Mit Furlough Travel",
				"furlough": furlough,
				"direction": "Back to the Field",
				"travel_date": today(),
				"from_place": "Antioch",
				"to_place": "Corinth",
			}
		)
		self.assertEqual(travel.route, "Antioch to Corinth")
		with self.assertRaises(frappe.MandatoryError):
			make({"doctype": "Mit Furlough Supporter Visit", "furlough": furlough})

	def test_next_term_plan_is_written_in_the_editor_and_prints(self):
		self.assertEqual(renderer.get_registry()["Mit Furlough Next Term Plan"]["outputs"], ["pdf", "print"])
		_, _, furlough = make_furlough("plan")
		plan = make(
			{
				"doctype": "Mit Furlough Next Term Plan",
				"furlough": furlough,
				"plan_name": "The next four years",
				"blocks": [{"block_type": "Heading", "heading": "Back to Cyprus"}],
			}
		)
		self.assertIn("Back to Cyprus", renderer.render(plan, "print"))
