# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Correspondence lists added with the grouped menu: greeting cards, text messages,
testimonies and the sending plan, who may read each, and the menu's three groups."""

import json
import os
from datetime import date

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from missionsit.mit_correspondence.doctype.mit_correspondence_sending_plan import (
	mit_correspondence_sending_plan as plan,
)
from missionsit.mit_correspondence.doctype.mit_correspondence_text_message.mit_correspondence_text_message import (
	get_text_count,
)

CARD = "Mit Correspondence Greeting Card"
TEXT = "Mit Correspondence Text Message"
TESTIMONY = "Mit Correspondence Testimonies"
PLAN = "Mit Correspondence Sending Plan"
LETTER = "Mit Correspondence Prayer Letter"
LIST = "Mit Correspondence Mailing List"
SUPPORTER = "Mit Contacts Supporter"
MENU = os.path.join(os.path.dirname(__file__), "sidebar", "mit_correspondence", "mit_correspondence.json")


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_missionary(key: str) -> tuple[str, str]:
	user = make(
		{
			"doctype": "User",
			"email": f"letters-{key}@example.com",
			"first_name": f"Letters {key}",
			"send_welcome_email": 0,
			"roles": [{"role": "Missionary"}],
		}
	).name
	return user, make(
		{"doctype": "Mit Directory Missionaries", "missionary_name": f"Letters {key}", "user": user}
	).name


class TestCorrespondenceLists(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user_a, cls.a = make_missionary("a")
		cls.user_b, cls.b = make_missionary("b")
		cls.supporter_a = make(
			{
				"doctype": SUPPORTER,
				"full_name": "Letters Supporter A",
				"missionary": cls.a,
				"mobile_no": "+30 690 000 0001",
				"birthday": add_days(today(), 20 - 365 * 40),
			}
		).name
		cls.quiet_a = make(
			{
				"doctype": SUPPORTER,
				"full_name": "Letters Quiet A",
				"missionary": cls.a,
				"mobile_no": "+30 690 000 0002",
				"status": "Do Not Contact",
			}
		).name
		cls.supporter_b = make(
			{"doctype": SUPPORTER, "full_name": "Letters Supporter B", "missionary": cls.b}
		).name
		cls.list_a = make(
			{
				"doctype": LIST,
				"list_name": "Letters list A",
				"missionary": cls.a,
				"members": [{"supporter": cls.supporter_a}, {"supporter": cls.quiet_a}],
			}
		).name
		cls.list_b = make({"doctype": LIST, "list_name": "Letters list B", "missionary": cls.b}).name

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def card(self, **values):
		return frappe.get_doc({"doctype": CARD, "supporter": self.supporter_a, **values})

	def test_card_takes_the_birthday_and_is_posted_early(self):
		frappe.set_user(self.user_a)
		card = self.card(occasion="Birthday").insert()
		self.assertEqual(card.missionary, self.a)
		occasion = getdate(card.occasion_date)
		birthday = getdate(frappe.db.get_value(SUPPORTER, self.supporter_a, "birthday"))
		self.assertEqual((occasion.month, occasion.day), (birthday.month, birthday.day))
		self.assertGreaterEqual(occasion, getdate(today()))
		expected = max(getdate(add_days(occasion, -5)), getdate(today()))
		self.assertEqual(getdate(card.send_by), expected)
		email = self.card(occasion="Birthday", send_as="Email").insert()
		self.assertEqual(getdate(email.send_by), occasion)

	def test_card_follows_a_changed_occasion_and_date(self):
		frappe.set_user(self.user_a)
		frappe.db.set_value(SUPPORTER, self.supporter_a, "anniversary", "2001-06-15")
		card = self.card(occasion="Birthday").insert()
		birthday = getdate(card.occasion_date)
		card.occasion = "Anniversary"
		card.save()
		occasion = getdate(card.occasion_date)
		self.assertEqual((occasion.month, occasion.day), (6, 15))
		expected = max(getdate(add_days(occasion, -5)), getdate(today()))
		self.assertEqual(getdate(card.send_by), expected)
		card.send_as = "Email"
		card.save()
		self.assertEqual(getdate(card.send_by), occasion)

		# a birthday says nothing about Christmas, so the date is asked for
		card.occasion = "Christmas"
		self.assertRaises(frappe.ValidationError, card.save)
		card.reload()
		later = add_days(birthday, 400)
		card.update({"occasion": "Christmas", "occasion_date": later, "send_as": "Card by Post"})
		card.save()
		self.assertEqual(getdate(card.send_by), getdate(add_days(later, -5)))

	def test_card_keeps_the_dates_that_the_user_sets(self):
		frappe.set_user(self.user_a)
		day = getdate(add_days(today(), 90))
		card = self.card(occasion="Christmas", occasion_date=day).insert()
		card.occasion = "Other"  # still the same day, which the user typed
		card.save()
		self.assertEqual(getdate(card.occasion_date), day)
		earlier = getdate(add_days(day, -20))
		card.update({"occasion_date": add_days(day, 1), "send_by": earlier})
		card.save()
		self.assertEqual(getdate(card.send_by), earlier)
		card.message = "Grace and peace"
		card.save()
		self.assertEqual(getdate(card.send_by), earlier)
		card.occasion_date = None
		card.save()
		self.assertEqual(getdate(card.send_by), earlier)

	def test_card_needs_a_date_and_a_supporter_in_reach(self):
		frappe.set_user(self.user_a)
		with self.assertRaises(frappe.ValidationError):
			self.card(occasion="Christmas").insert()
		with self.assertRaises(frappe.PermissionError):
			self.card(occasion="Christmas", occasion_date="2027-12-25", supporter=self.supporter_b).insert()
		with self.assertRaises(frappe.ValidationError):
			self.card(occasion="Christmas", occasion_date="2027-12-25", supporter=self.quiet_a).insert()

	def test_sent_card_is_logged_once(self):
		frappe.set_user(self.user_a)
		card = self.card(occasion="Get Well", send_by=today(), message="Letters get well").insert()
		self.assertFalse(card.correspondence_log)
		card.status = "Sent"
		card.save()
		card.reload()
		self.assertEqual(getdate(card.sent_on), getdate(today()))
		self.assertTrue(card.correspondence_log)
		card.save()
		self.assertEqual(frappe.db.count("Mit Correspondence Log", {"notes": "Letters get well"}), 1)

	def test_cards_are_kept_to_their_missionary(self):
		frappe.set_user(self.user_a)
		name = self.card(occasion="Christmas", send_by=today()).insert().name
		frappe.set_user(self.user_b)
		self.assertNotIn(name, frappe.get_list(CARD, pluck="name"))
		self.assertFalse(frappe.has_permission(CARD, "read", name))

	def test_text_counts_and_reaches_only_mobiles_that_may_be_contacted(self):
		for letter, counts in {
			"x": {0: 0, 160: 1, 161: 2, 306: 2, 307: 3},
			"\N{GREEK SMALL LETTER ALPHA}": {70: 1, 71: 2, 134: 2, 140: 3},
			"🙏": {35: 1, 36: 2},
			"€": {80: 1, 81: 2},  # a character of the phone alphabet that takes the room of two
		}.items():
			for characters, texts in counts.items():
				self.assertEqual(get_text_count(letter * characters), texts, (letter, characters))
		curly = "Don\N{RIGHT SINGLE QUOTATION MARK}t "
		self.assertEqual(get_text_count(curly + "x" * 132), 3)  # one such character is enough
		self.assertEqual(get_text_count("Señor, ¿qué hay?\n" + "É" * 144), 2)
		frappe.set_user(self.user_a)
		text = frappe.get_doc(
			{
				"doctype": TEXT,
				"message_title": "Letters text",
				"mailing_list": self.list_a,
				"message": "x" * 200,
			}
		).insert()
		self.assertEqual((text.character_count, text.text_count, text.recipient_count), (200, 2, 1))
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(
				{
					"doctype": TEXT,
					"message_title": "Letters other",
					"mailing_list": self.list_b,
					"message": "Hi",
				}
			).insert()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{
					"doctype": TEXT,
					"message_title": "Letters long",
					"mailing_list": self.list_a,
					"message": "x" * 1601,
				}
			).insert()

	def test_testimony_sharing_rules(self):
		frappe.set_user(self.user_a)
		testimony = {
			"doctype": TESTIMONY,
			"testimony_title": "Letters testimony",
			"testimony": "<p>It happened.</p>",
		}
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({**testimony, "can_share": "Public"}).insert()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{**testimony, "can_share": "Not to Share", "uses": [{"used_on": today(), "piece": "Talk"}]}
			).insert()
		doc = frappe.get_doc(
			{
				**testimony,
				"can_share": "Public",
				"has_consent": 1,
				"uses": [
					{"used_on": "2026-01-05", "piece": "Talk"},
					{"used_on": "2026-03-01", "piece": "Email"},
				],
			}
		).insert()
		self.assertEqual(getdate(doc.last_used_on), date(2026, 3, 1))
		frappe.set_user(self.user_b)
		self.assertFalse(frappe.has_permission(TESTIMONY, "read", doc.name))

	def test_next_due_dates(self):
		self.assertEqual(plan.get_next_due("Monthly", None, "2027-02-01"), date(2027, 2, 1))
		self.assertEqual(plan.get_next_due("Weekly", date(2027, 1, 1), None), date(2027, 1, 8))
		self.assertEqual(plan.get_next_due("Quarterly", date(2027, 1, 31), None), date(2027, 4, 30))
		self.assertEqual(plan.get_next_due("Yearly", date(2026, 12, 25), None), date(2027, 12, 25))

	def test_plan_reads_the_last_piece_sent_by_its_missionary(self):
		frappe.set_user("Administrator")
		make(
			{
				"doctype": LETTER,
				"title": "Letters sent A",
				"missionary": self.a,
				"status": "Sent",
				"letter_date": "2026-11-10",
			}
		)
		make(
			{
				"doctype": LETTER,
				"title": "Letters draft A",
				"missionary": self.a,
				"status": "Draft",
				"letter_date": "2026-12-01",
			}
		)
		make(
			{
				"doctype": LETTER,
				"title": "Letters sent B",
				"missionary": self.b,
				"status": "Sent",
				"letter_date": "2026-12-05",
			}
		)
		frappe.set_user(self.user_a)
		doc = frappe.get_doc(
			{
				"doctype": PLAN,
				"plan_title": "Letters plan",
				"piece": "Prayer Letter",
				"frequency": "Monthly",
				"start_on": "2026-01-01",
			}
		).insert()
		self.assertEqual(
			(getdate(doc.last_sent_on), getdate(doc.next_due_on)), (date(2026, 11, 10), date(2026, 12, 10))
		)
		frappe.set_user("Administrator")
		make(
			{
				"doctype": LETTER,
				"title": "Letters sent A again",
				"missionary": self.a,
				"status": "Sent",
				"letter_date": "2026-12-12",
			}
		)
		plan.refresh_sending_plans()
		self.assertEqual(getdate(frappe.db.get_value(PLAN, doc.name, "next_due_on")), date(2027, 1, 12))

	def test_menu_groups_the_lists_in_three(self):
		with open(MENU) as f:
			items = json.load(f)["items"]
		groups, current = {}, None
		for item in items:
			if item["type"] == "Section Break":
				current = groups.setdefault(item["label"], [])
			elif item["type"] == "Link" and current is not None:
				current.append(item)
		self.assertEqual(list(groups), ["Keep in Touch", "Letters and Print", "Sending"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		for links in groups.values():
			for link in links:
				self.assertTrue(frappe.db.exists("DocType", link["link_to"]), link["link_to"])
		icons = [link["icon"] for links in groups.values() for link in links]
		self.assertEqual(len(icons), len(set(icons)))
