# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the follow-up tasks of each morning: one for each birthday, anniversary and lapse, for the
supporter's own missionary, and none that the settings or the supporter rule out."""

from datetime import date

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate

from missionsit.mit_configs.test_configs_settings import set_value
from missionsit.mit_correspondence.follow_up_tasks import get_calls, get_cards, make_follow_up_tasks
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_overview.page.overview import overview
from missionsit.patches import start_follow_up_tasks

SETTINGS = "Mit Configs Correspondence Settings"
SUPPORTER = "Mit Contacts Supporter"
TASK = "Mit Correspondence Ministry Task"
DONATION = "Mit Stewardship Donation"


class TestFollowUpTasks(IntegrationTestCase):
	def setUp(self):
		self.user, self.missionary = make_missionary("follow-up")
		self.today = getdate()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def supporter(self, last_gift: int | None = None, **values) -> str:
		"""A supporter, with a gift *last_gift* days ago."""
		name = make(
			{
				"doctype": SUPPORTER,
				"full_name": "Follow Up Friend",
				"missionary": self.missionary,
				**values,
			}
		).name
		if last_gift is not None:
			self.gift(name, last_gift)
		return name

	def gift(self, supporter: str, days_ago: int) -> None:
		make(
			{
				"doctype": DONATION,
				"supporter": supporter,
				"missionary": self.missionary,
				"amount": 50,
				"donation_date": add_days(self.today, -days_ago),
			}
		)

	def tags(self, supporter: str) -> list[str]:
		tags = frappe.get_all(TASK, filters={"supporter": supporter, "tag": ["!=", "Thank"]}, pluck="tag")
		return sorted(tags)

	def gets_call(self, supporter: str, in_days: int = 0) -> bool:
		return supporter in {task["supporter"] for task in get_calls(add_days(self.today, in_days))}

	def test_each_event_gets_one_task_for_the_supporters_missionary(self):
		supporter = self.supporter(200, birthday=self.today, anniversary=self.today)
		later = self.supporter(birthday=add_days(self.today, 2), anniversary=add_days(self.today, 5))
		make_follow_up_tasks()
		self.assertEqual(self.tags(supporter), ["Anniversary", "Birthday", "Lapsed"])
		self.assertEqual(self.tags(later), ["Birthday"])
		frappe.set_user(self.user)
		tasks = frappe.get_list(TASK, filters={"supporter": supporter}, fields=["missionary", "due_date"])
		self.assertIn((self.missionary, self.today), {(task.missionary, task.due_date) for task in tasks})

	def test_a_second_run_adds_nothing_even_when_a_task_is_done_or_cancelled(self):
		supporter = self.supporter(200, birthday=self.today, anniversary=self.today)
		make_follow_up_tasks()
		frappe.db.set_value(TASK, {"supporter": supporter, "tag": "Birthday"}, "status", "Completed")
		frappe.db.set_value(TASK, {"supporter": supporter, "tag": "Lapsed"}, "status", "Cancelled")
		make_follow_up_tasks()
		self.assertEqual(self.tags(supporter), ["Anniversary", "Birthday", "Lapsed"])

	def test_do_not_contact_and_the_switches_are_kept(self):
		closed = self.supporter(200, birthday=self.today, anniversary=self.today, status="Do Not Contact")
		supporter = self.supporter(200, birthday=self.today, anniversary=self.today)
		for fieldname in ("birthday_tasks", "anniversary_tasks", "lapsed_tasks"):
			set_value(SETTINGS, fieldname, 0)
		make_follow_up_tasks()
		self.assertEqual(self.tags(supporter), [])
		set_value(SETTINGS, "birthday_tasks", 1)
		set_value(SETTINGS, "lapsed_tasks", 1)
		make_follow_up_tasks()
		self.assertEqual(self.tags(supporter), ["Birthday", "Lapsed"])
		self.assertEqual(self.tags(closed), [])

	def test_a_supporter_lapses_only_after_a_gift_and_once_each_time(self):
		self.assertFalse(self.gets_call(self.supporter()))
		supporter = self.supporter(89)
		self.assertFalse(self.gets_call(supporter))
		self.assertTrue(self.gets_call(supporter, in_days=1))
		set_value(SETTINGS, "lapsed_days", 60)
		make_follow_up_tasks()
		self.assertFalse(self.gets_call(supporter))
		self.gift(supporter, 0)
		self.assertFalse(self.gets_call(supporter, in_days=59))
		self.assertTrue(self.gets_call(supporter, in_days=60))
		self.assertFalse(self.gets_call(self.supporter(800)))
		self.assertFalse(self.gets_call(self.supporter(200, status="Lapsed")))

	def test_a_lapse_gets_no_second_call_when_the_days_are_raised(self):
		supporter = self.supporter(95)
		frappe.db.set_value(DONATION, {"supporter": supporter}, "creation", add_days(self.today, -95))
		make_follow_up_tasks()
		frappe.db.set_value(
			TASK, {"supporter": supporter, "tag": "Lapsed"}, "creation", add_days(self.today, -5)
		)
		set_value(SETTINGS, "lapsed_days", 95)
		self.assertFalse(self.gets_call(supporter))
		# A gift from before that call, recorded after it, starts a new count.
		self.gift(supporter, 10)
		self.assertFalse(self.gets_call(supporter, in_days=84))
		self.assertTrue(self.gets_call(supporter, in_days=85))

	def test_a_quarterly_or_yearly_gift_is_not_missed_before_it_is_due(self):
		for doctype, frequency, status, not_yet, missed in (
			("Mit Stewardship Pledge", "Quarterly", "Giving", 170, 190),
			("Mit Stewardship Recurring Donation", "Annual", "Active", 440, 460),
		):
			with self.subTest(frequency=frequency):
				supporters = [self.supporter(not_yet), self.supporter(missed)]
				for supporter in supporters:
					make(
						{
							"doctype": doctype,
							"supporter": supporter,
							"missionary": self.missionary,
							"amount": 100,
							"frequency": frequency,
							"status": status,
							"start_date": add_days(self.today, -500),
						}
					)
				self.assertEqual([self.gets_call(supporter) for supporter in supporters], [False, True])

	def test_a_birthday_on_29_february_counts_on_the_28th_in_other_years(self):
		supporter = self.supporter(birthday="1980-02-29")
		for day, due in (
			(date(2027, 2, 24), False),
			(date(2027, 2, 25), True),
			(date(2027, 3, 1), False),
			(date(2028, 2, 25), False),
			(date(2028, 2, 26), True),
		):
			with self.subTest(day=day):
				cards = get_cards("Birthday", "birthday", day)
				self.assertEqual(supporter in {card["supporter"] for card in cards}, due)

	def test_the_overview_shows_a_card_as_planned_when_its_task_is_there(self):
		supporter = self.supporter(birthday=self.today, anniversary=self.today)
		make_follow_up_tasks()
		frappe.db.set_value(TASK, {"supporter": supporter, "tag": "Birthday"}, "status", "Completed")
		frappe.set_user(self.user)
		cards = [item for item in overview.get_coming_up() if item["name"] == supporter]
		self.assertEqual(
			{(card["kind"], card["planned"]) for card in cards}, {("Birthday", True), ("Anniversary", True)}
		)

	def test_a_card_planned_by_hand_counts(self):
		supporter = self.supporter(anniversary=self.today)
		frappe.set_user(self.user)
		overview.plan_action(SUPPORTER, supporter, "Anniversary", str(self.today))
		frappe.set_user("Administrator")
		make_follow_up_tasks()
		self.assertEqual(self.tags(supporter), ["Anniversary"])

	def test_the_number_of_queries_does_not_grow_with_the_supporters(self):
		for _number in range(12):
			self.supporter(200, birthday=self.today)
		with self.assertQueryCount(10):
			self.assertGreaterEqual(len(list(get_calls(self.today))), 12)
			self.assertGreaterEqual(len(list(get_cards("Birthday", "birthday", self.today))), 12)

	def test_settings_saved_before_have_the_new_switches_on(self):
		frappe.db.delete("Singles", {"doctype": SETTINGS})
		start_follow_up_tasks.execute()
		self.assertFalse(frappe.db.get_singles_dict(SETTINGS))
		frappe.db.set_single_value(SETTINGS, {"send_campaigns": 0, "lapsed_tasks": 0})
		start_follow_up_tasks.execute()
		saved = frappe.db.get_singles_dict(SETTINGS)
		self.assertEqual(
			[saved[field] for field in ("send_campaigns", "lapsed_tasks", "birthday_tasks", "lapsed_days")],
			["0", "0", "1", "90"],
		)
