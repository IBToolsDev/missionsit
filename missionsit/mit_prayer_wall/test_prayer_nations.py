# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Prayer Wall's new lists: who may read each, the people in meetings and fasts, the dates
that come round again, and the menu's three groups."""

import json
import os
from datetime import date, datetime

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_prayer_wall import nations
from missionsit.mit_prayer_wall.doctype.mit_prayer_meeting.mit_prayer_meeting import get_next_meeting
from missionsit.mit_prayer_wall.page.prayer_wall import prayer_wall

PERSECUTED = "Mit Prayer Persecuted Church"
PEOPLE_GROUP = "Mit Prayer People Group"
MEETING = "Mit Prayer Meeting"
FAST = "Mit Prayer Fasting Day"
REQUEST = "Mit Prayer Request"
MENU = os.path.join(os.path.dirname(__file__), "sidebar", "mit_prayer_wall", "mit_prayer_wall.json")


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_missionary(key: str) -> tuple[str, str]:
	user = make(
		{
			"doctype": "User",
			"email": f"nations-{key}@example.com",
			"first_name": f"Nations {key}",
			"send_welcome_email": 0,
			"roles": [{"role": "Missionary"}],
		}
	).name
	return user, make(
		{"doctype": "Mit Directory Missionaries", "missionary_name": f"Nations {key}", "user": user}
	).name


class TestPrayerNations(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user_a, cls.a = make_missionary("a")
		cls.user_b, cls.b = make_missionary("b")
		cls.supporter_b = make(
			{"doctype": "Mit Contacts Supporter", "full_name": "Nations Supporter B", "missionary": cls.b}
		).name
		cls.request_b = make({"doctype": REQUEST, "request_title": "Nations B", "missionary": cls.b}).name

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_persecuted_church_is_kept_to_its_missionary(self):
		frappe.set_user(self.user_a)
		name = (
			frappe.get_doc({"doctype": PERSECUTED, "alias": "Nations Brother", "country": "Greece"})
			.insert()
			.name
		)
		self.assertEqual(frappe.db.get_value(PERSECUTED, name, "missionary"), self.a)
		frappe.set_user(self.user_b)
		self.assertNotIn(name, frappe.get_list(PERSECUTED, pluck="name"))
		self.assertFalse(frappe.has_permission(PERSECUTED, "read", name))

	def test_people_groups_are_shared_but_changed_only_by_who_added_them(self):
		frappe.set_user(self.user_a)
		name = frappe.get_doc({"doctype": PEOPLE_GROUP, "people_name": "Nations People"}).insert().name
		frappe.set_user(self.user_b)
		self.assertTrue(frappe.has_permission(PEOPLE_GROUP, "read", name))
		self.assertFalse(frappe.has_permission(PEOPLE_GROUP, "write", name))

	def test_people_in_a_meeting_are_the_missionarys_own_and_named(self):
		meeting = {
			"doctype": MEETING,
			"meeting_title": "Nations Meeting",
			"missionary": self.a,
			"starts_on": "2026-12-01 19:00",
		}
		with self.assertRaises(frappe.ValidationError):
			make({**meeting, "attendees": [{"supporter": self.supporter_b}]})
		with self.assertRaises(frappe.ValidationError):
			make({**meeting, "attendees": [{"attended": 1}]})
		doc = make({**meeting, "attendees": [{"user": self.user_a}]})
		self.assertEqual(doc.attendees[0].attendee_name, "Nations a")

	def test_a_fast_ends_after_it_starts_and_keeps_to_own_requests(self):
		fast = {"doctype": FAST, "fast_title": "Nations Fast", "missionary": self.a, "need": "Rain"}
		with self.assertRaises(frappe.ValidationError):
			make({**fast, "fast_date": "2026-12-10", "end_date": "2026-12-09"})
		with self.assertRaises(frappe.ValidationError):
			make({**fast, "fast_date": "2026-12-10", "prayer_request": self.request_b})

	def test_percentages_stay_from_0_to_100(self):
		with self.assertRaises(frappe.ValidationError):
			make({"doctype": PEOPLE_GROUP, "people_name": "Nations Odd", "percent_evangelical": 101})

	def test_a_prayer_day_keeps_only_the_link_it_prays_for(self):
		group = make({"doctype": PEOPLE_GROUP, "people_name": "Nations Day People"}).name
		day = make(
			{
				"doctype": "Mit Prayer Day",
				"day_title": "Nations Day",
				"prayer_date": "2026-03-01",
				"focus": "People Group",
				"people_group": group,
				"country": "Greece",
			}
		)
		self.assertEqual((day.people_group, day.country), (group, None))

	def test_yearly_days_and_repeating_meetings_come_round_again(self):
		after = date(2026, 12, 22)
		self.assertEqual(nations.get_next_day("2020-01-03", True, after), date(2027, 1, 3))
		self.assertEqual(nations.get_next_day("2020-12-25", True, after), date(2026, 12, 25))
		self.assertEqual(nations.get_next_day("2024-02-29", True, after), date(2027, 2, 28))
		self.assertIsNone(nations.get_next_day("2026-12-01", False, after))
		now = datetime(2026, 12, 22, 12, 0)
		self.assertEqual(get_next_meeting("2026-12-16 19:00", "Weekly", now), datetime(2026, 12, 23, 19, 0))
		self.assertEqual(get_next_meeting("2026-12-22 08:00", "Weekly", now), datetime(2026, 12, 29, 8, 0))
		self.assertEqual(get_next_meeting("2026-10-31 19:00", "Monthly", now), datetime(2026, 12, 31, 19, 0))
		self.assertIsNone(get_next_meeting("2026-12-01 19:00", "Once", now))

	def test_menu_groups_the_lists_in_three(self):
		with open(MENU) as f:
			items = json.load(f)["items"]
		groups, current = {}, None
		for item in items:
			if item["type"] == "Section Break":
				current = groups.setdefault(item["label"], [])
			elif item["type"] == "Link" and current is not None:
				current.append(item["label"])
		self.assertEqual(list(groups), ["Prayers", "Intercessors", "The Nations"])
		self.assertEqual(groups["The Nations"], list(prayer_wall.NATIONS))
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		for label in prayer_wall.NATIONS.values():
			self.assertTrue(frappe.db.exists("DocType", label), label)
