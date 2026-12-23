# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for Gift Thank Yous, Mailing Lists and Postal Mailings: which gifts get a thank-you, what thanking
does, who is on a list or a mailing, and that a missionary reaches only their own supporters."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from missionsit.mit_correspondence.doctype.mit_correspondence_gift_thank_you import (
	mit_correspondence_gift_thank_you as thanks,
)
from missionsit.mit_correspondence.doctype.mit_correspondence_mailing_list import (
	mit_correspondence_mailing_list as mailing_lists,
)
from missionsit.mit_correspondence.doctype.mit_correspondence_postal_mailing import (
	mit_correspondence_postal_mailing as mailings,
)
from missionsit.mit_overview.page.overview.overview import get_calendar

DONATION = "Mit Stewardship Donation"
THANKS = "Mit Correspondence Gift Thank You"
LIST = "Mit Correspondence Mailing List"
MAILING = "Mit Correspondence Postal Mailing"
CAMPAIGN = "Mit Correspondence Email Campaign"
LETTER = "Mit Correspondence Prayer Letter"
LOG = "Mit Correspondence Log"
TASK = "Mit Correspondence Ministry Task"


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


def make_supporter(missionary: str, n: int, address: bool = False, **fields) -> str:
	doc = {
		"doctype": "Mit Contacts Supporter",
		"full_name": f"Letters Supporter {n}",
		"missionary": missionary,
		"email": f"letters-supporter-{n}@example.com",
		"status": "Active",
		**fields,
	}
	if address:
		doc["address"] = make(
			{
				"doctype": "Address",
				"address_title": doc["full_name"],
				"address_type": "Personal",
				"address_line1": f"{n} Letters Street",
				"city": "Corinth",
				"country": "Greece",
			}
		).name
	return make(doc).name


def give(supporter: str, days_ago: int = 0, **fields) -> str:
	return make(
		{
			"doctype": DONATION,
			"supporter": supporter,
			"amount": 50,
			"donation_date": add_days(today(), -days_ago),
			**fields,
		}
	).name


class TestCorrespondenceRecords(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user_a, cls.a = make_missionary("a")
		cls.user_b, cls.b = make_missionary("b")
		cls.paper = make_supporter(cls.a, 1, address=True, media_preference="Paper", consent_email=1)
		cls.email = make_supporter(cls.a, 2, media_preference="Email", consent_email=1)
		cls.no_address = make_supporter(cls.a, 3, media_preference="Paper")
		cls.quiet = make_supporter(cls.a, 4, address=True, media_preference="Both", status="Do Not Contact")
		cls.other = make_supporter(cls.b, 5, address=True, media_preference="Paper")

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_which_gifts_get_a_thank_you(self):
		gift = give(self.email, days_ago=2)
		doc = frappe.get_doc(THANKS, {"donation": gift})
		self.assertEqual(
			(doc.supporter_name, doc.missionary, doc.status), ("Letters Supporter 2", self.a, "To Thank")
		)
		self.assertEqual(getdate(doc.due_date), getdate(add_days(today(), thanks.SETTINGS.thank_days - 2)))
		later = give(self.email, is_recurring=1)
		self.assertFalse(frappe.db.exists(THANKS, {"donation": later}))
		old = give(self.email, days_ago=thanks.SETTINGS.thank_window_days + 5)
		self.assertFalse(frappe.db.exists(THANKS, {"donation": old}))
		frappe.delete_doc(DONATION, gift)
		self.assertFalse(frappe.db.exists(THANKS, {"donation": gift}))

	def test_thanking_logs_it_and_closes_the_task(self):
		supporter = make_supporter(self.a, 6)
		gift = give(supporter)
		task = frappe.db.get_value(TASK, {"supporter": supporter, "task_type": "Thank You"})
		self.assertTrue(task, "the first gift makes a Thank You task")
		frappe.set_user(self.user_a)
		doc = frappe.get_doc(THANKS, {"donation": gift})
		doc.update({"status": "Thanked", "thank_by": "Phone Call", "message": "Called to say thanks."})
		doc.save()
		self.assertEqual(str(doc.thanked_on), today())
		frappe.set_user("Administrator")
		log = frappe.db.get_value(
			LOG, {"supporter": supporter}, ["correspondence_type", "missionary"], as_dict=True
		)
		self.assertEqual((log.correspondence_type, log.missionary), ("Phone Call", self.a))
		self.assertEqual(frappe.db.get_value(TASK, task, "status"), "Completed")

	def test_email_thanks(self):
		doc = frappe.get_doc(THANKS, {"donation": give(self.paper)})
		frappe.set_user(self.user_a)
		self.assertRaises(frappe.ValidationError, thanks.email_thanks, doc.name)
		frappe.db.set_value(THANKS, doc.name, "message", "Thank you.\nWe pray for you.")
		with patch("frappe.sendmail") as sendmail:
			thanks.email_thanks(doc.name)
		self.assertEqual(sendmail.call_args.kwargs["recipients"], ["letters-supporter-1@example.com"])
		self.assertIn("<p>We pray for you.</p>", sendmail.call_args.kwargs["message"])
		self.assertEqual(frappe.db.get_value(THANKS, doc.name, ["status", "thank_by"]), ("Thanked", "Email"))
		frappe.set_user(self.user_b)
		self.assertNotIn(doc.name, frappe.get_list(THANKS, pluck="name"))
		self.assertRaises(frappe.PermissionError, thanks.email_thanks, doc.name)

	def test_a_waiting_thank_you_follows_a_corrected_gift(self):
		first, second = make_supporter(self.a, 7), make_supporter(self.a, 8)
		gift = frappe.get_doc(DONATION, give(first))
		doc = frappe.get_doc(THANKS, {"donation": gift.name})
		doc.message = "Dear Letters Supporter 7, thank you."
		doc.save()
		gift.amount = 700
		gift.save()
		doc.reload()
		self.assertEqual((doc.amount, doc.message), (700, "Dear Letters Supporter 7, thank you."))
		gift.supporter = second
		gift.save()
		doc.reload()
		self.assertEqual((doc.supporter, doc.supporter_name), (second, "Letters Supporter 8"))
		self.assertFalse(doc.message, "a message to the first supporter does not go to the second")
		tasks = frappe.get_all(
			TASK, filters={"supporter": ["in", [first, second]]}, fields=["title", "supporter"]
		)
		self.assertEqual([task.supporter for task in tasks], [second])
		self.assertIn("Letters Supporter 8", tasks[0].title)

	def test_a_thanked_gift_keeps_who_was_thanked(self):
		first, second = make_supporter(self.a, 9), make_supporter(self.a, 10)
		gift = frappe.get_doc(DONATION, give(first))
		doc = frappe.get_doc(THANKS, {"donation": gift.name})
		doc.update({"status": "Thanked", "thank_by": "Card", "message": "Thank you."})
		doc.save()
		gift.supporter, gift.amount = second, 700
		gift.save()
		doc.reload()
		self.assertEqual((doc.supporter, doc.amount, doc.message), (first, 50, "Thank you."))

	def test_email_thanks_goes_to_the_giver_the_gift_names_now(self):
		first, second = make_supporter(self.a, 11), make_supporter(self.a, 12)
		doc = frappe.get_doc(THANKS, {"donation": give(first)})
		frappe.db.set_value(THANKS, doc.name, "message", "Dear Letters Supporter 11")
		# As a gift changed outside its form, by an import or a script.
		frappe.db.set_value(DONATION, doc.donation, "supporter", second)
		with patch("frappe.sendmail") as sendmail:
			self.assertRaises(frappe.ValidationError, thanks.email_thanks, doc.name)
		sendmail.assert_not_called()

	def test_mailing_list_holds_own_supporters_by_preference(self):
		frappe.set_user(self.user_a)
		doc = frappe.get_doc({"doctype": LIST, "list_name": "Letters Paper"}).insert()
		self.assertEqual(doc.missionary, self.a)
		self.assertEqual(doc.add_supporters(["Paper", "Both"]), 2)
		self.assertEqual({r.supporter for r in doc.members}, {self.paper, self.no_address})
		self.assertEqual(doc.add_supporters(["Paper"]), 0)
		doc.append("members", {"supporter": self.other})
		self.assertRaises(frappe.PermissionError, doc.save)
		frappe.set_user(self.user_b)
		self.assertNotIn(doc.name, frappe.get_list(LIST, pluck="name"))

	def test_campaign_to_a_list_reaches_its_members_with_consent(self):
		members = [{"supporter": s} for s in (self.paper, self.no_address)]
		mailing_list = make(
			{"doctype": LIST, "list_name": "Letters Campaign", "missionary": self.a, "members": members}
		)
		campaign = make(
			{
				"doctype": CAMPAIGN,
				"title": "Letters Campaign",
				"missionary": self.a,
				"mailing_list": mailing_list.name,
				"content": "<p>News</p>",
			}
		)
		self.assertEqual(campaign._collect_recipients(), ["letters-supporter-1@example.com"])
		other_list = make({"doctype": LIST, "list_name": "Letters B", "missionary": self.b})
		campaign.mailing_list = other_list.name
		self.assertRaises(frappe.ValidationError, campaign.save)

	def test_a_title_may_be_used_again(self):
		title = "Letters Christmas 2026"
		for doctype in (LETTER, CAMPAIGN):
			doc = {"doctype": doctype, "title": title}
			names = {make({**doc, "missionary": missionary}).name for missionary in (self.a, self.a, self.b)}
			self.assertEqual(len(names), 3)
			self.assertNotIn(title, names)
			self.assertEqual(frappe.db.count(doctype, {"title": title}), 3)

	def test_the_calendar_names_a_campaign_by_its_title(self):
		campaign = make(
			{
				"doctype": CAMPAIGN,
				"title": "Letters Easter",
				"missionary": self.a,
				"status": "Scheduled",
				"scheduled_date": today(),
			}
		)
		shown = next(item for item in get_calendar() if item["name"] == campaign.name)
		self.assertEqual(shown["title"], "Letters Easter")

	def test_campaign_greets_each_supporter_by_name(self):
		_user, missionary = make_missionary("names")
		for n, first_name in ((21, "Phebe"), (22, None)):
			make_supporter(missionary, n, first_name=first_name, consent_email=1)
		campaign = make(
			{
				"doctype": CAMPAIGN,
				"title": "Letters Names",
				"subject": "{first_name}, news from Corinth",
				"missionary": missionary,
				"blocks": [{"block_type": "Text", "content": "<p>Dear {first_name},</p>"}],
			}
		)
		with patch("frappe.sendmail") as sendmail:
			campaign.send_now()
		sent = {c.kwargs["recipients"][0]: c.kwargs for c in sendmail.call_args_list}
		phebe = sent["letters-supporter-21@example.com"]
		self.assertEqual(phebe["subject"], "Phebe, news from Corinth")
		self.assertIn("Dear Phebe,", phebe["message"])
		# Made from All Contacts, with no First Name: "Letters Supporter 22".
		self.assertIn("Dear Letters,", sent["letters-supporter-22@example.com"]["message"])

	def test_postal_mailing_from_paper_supporters_to_the_log(self):
		frappe.set_user(self.user_a)
		doc = frappe.get_doc(
			{
				"doctype": MAILING,
				"mailing_title": "Letters Mailing",
				"piece": "Card",
				"postage_per_piece": 1.5,
			}
		).insert()
		self.assertEqual(doc.get_recipients(), (1, 1))
		self.assertEqual([r.supporter for r in doc.recipients], [self.paper])
		self.assertIn("1 Letters Street", doc.recipients[0].address_display)
		self.assertEqual((doc.piece_count, doc.total_postage), (1, 1.5))
		html = frappe.get_print(MAILING, doc.name, print_format="Mit Postal Mailing Address Labels")
		self.assertIn("Letters Supporter 1", html)
		doc.append("recipients", {"supporter": self.other})
		self.assertRaises(frappe.PermissionError, doc.save)
		doc.reload()
		doc.status = "Sent"
		self.assertRaises(frappe.ValidationError, doc.save)
		doc.reload()
		self.assertEqual(doc.mark_sent(), 1)
		self.assertTrue(
			frappe.db.exists(
				LOG, {"supporter": self.paper, "subject": "Letters Mailing", "missionary": self.a}
			)
		)
		self.assertRaises(frappe.ValidationError, doc.get_recipients)

	def test_log_entries_belong_to_the_supporters_missionary(self):
		frappe.set_user(self.user_a)
		mine = frappe.get_doc({"doctype": LOG, "supporter": self.email, "subject": "Letters Note"}).insert()
		self.assertEqual(mine.missionary, self.a)
		steal = frappe.get_doc({"doctype": LOG, "supporter": self.other, "subject": "Letters Other"})
		self.assertRaises((frappe.ValidationError, frappe.PermissionError), steal.insert)
		frappe.set_user(self.user_b)
		self.assertNotIn(mine.name, frappe.get_list(LOG, pluck="name"))

	def test_patch_fills_the_log_missionary(self):
		from missionsit.patches import fill_correspondence_log_missionary

		name = make({"doctype": LOG, "supporter": self.email, "subject": "Letters Patch"}).name
		frappe.db.set_value(LOG, name, "missionary", None)
		fill_correspondence_log_missionary.execute()
		self.assertEqual(frappe.db.get_value(LOG, name, "missionary"), self.a)

	def test_another_missionary_is_refused(self):
		gift = give(self.email)
		mailing_list = make({"doctype": LIST, "list_name": "Letters Refused", "missionary": self.a})
		mailing = make({"doctype": MAILING, "mailing_title": "Letters Refused", "missionary": self.a})
		mailing.append("recipients", {"supporter": self.paper})
		mailing.save()
		frappe.set_user(self.user_b)
		self.assertRaises(frappe.PermissionError, mailing_lists.add_supporters, mailing_list.name)
		self.assertRaises(frappe.PermissionError, mailings.get_recipients, mailing.name)
		self.assertRaises(frappe.PermissionError, mailings.mark_sent, mailing.name)
		frappe.db.delete(THANKS, {"donation": gift})
		steal = frappe.get_doc({"doctype": THANKS, "donation": gift})
		self.assertRaises(frappe.PermissionError, steal.insert)

	def test_recipient_address_is_always_the_supporters(self):
		other_address = frappe.db.get_value("Mit Contacts Supporter", self.other, "address")
		frappe.set_user(self.user_a)
		doc = frappe.get_doc({"doctype": MAILING, "mailing_title": "Letters Address"}).insert()
		doc.append("recipients", {"supporter": self.email, "address": other_address})
		doc.save()
		self.assertFalse(doc.recipients[0].address)
		self.assertFalse(doc.recipients[0].address_display)
		doc.append("recipients", {"supporter": self.quiet})
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_do_not_contact_gets_no_thank_you_email(self):
		supporter = make_supporter(self.a, 7)
		doc = frappe.get_doc(THANKS, {"donation": give(supporter)})
		frappe.db.set_value("Mit Contacts Supporter", supporter, "status", "Do Not Contact")
		frappe.db.set_value(THANKS, doc.name, "message", "Thank you.")
		with patch("frappe.sendmail") as sendmail:
			self.assertRaises(frappe.ValidationError, thanks.email_thanks, doc.name)
		sendmail.assert_not_called()
		self.assertFalse(frappe.db.exists(THANKS, {"donation": give(supporter)}))

	def test_new_recurring_schedule_is_thanked_once(self):
		supporter = make_supporter(self.a, 8)
		give(supporter, days_ago=10)
		schedule = make(
			{
				"doctype": "Mit Stewardship Recurring Donation",
				"supporter": supporter,
				"missionary": self.a,
				"amount": 20,
				"frequency": "Monthly",
				"status": "Active",
				"start_date": today(),
			}
		).name
		first = give(supporter, is_recurring=1, recurring_donation=schedule)
		second = give(supporter, is_recurring=1, recurring_donation=schedule)
		self.assertTrue(frappe.db.exists(THANKS, {"donation": first}))
		self.assertFalse(frappe.db.exists(THANKS, {"donation": second}))

	def test_thanking_twice_logs_once(self):
		supporter = make_supporter(self.a, 9)
		doc = frappe.get_doc(THANKS, {"donation": give(supporter)})
		for status in ("Thanked", "To Thank", "Thanked"):
			doc.update({"status": status, "thank_by": "Card"})
			doc.save()
		self.assertEqual(frappe.db.count(LOG, {"supporter": supporter}), 1)
