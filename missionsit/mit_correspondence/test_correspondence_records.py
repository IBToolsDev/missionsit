# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for Gift Thank Yous, Mailing Lists and Postal Mailings: which gifts get a thank-you, what thanking
does, who is on a list or a mailing, and that a missionary reaches only their own supporters."""

from unittest.mock import patch

import frappe
from frappe.email.doctype.email_account.email_account import EmailAccount
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_to_date, getdate, today

from missionsit.api import portal
from missionsit.mit_correspondence.doctype.mit_correspondence_email_campaign.email_campaign_scheduler import (
	send_due_campaigns,
)
from missionsit.mit_correspondence.doctype.mit_correspondence_gift_thank_you import (
	mit_correspondence_gift_thank_you as thanks,
)
from missionsit.mit_correspondence.doctype.mit_correspondence_mailing_list import (
	mit_correspondence_mailing_list as mailing_lists,
)
from missionsit.mit_correspondence.doctype.mit_correspondence_postal_mailing import (
	mit_correspondence_postal_mailing as mailings,
)
from missionsit.mit_correspondence.doctype.mit_correspondence_sending_plan.mit_correspondence_sending_plan import (
	get_last_sent,
)
from missionsit.mit_correspondence.page.correspondence.correspondence import get_attention
from missionsit.mit_overview.page.overview.overview import get_calendar
from missionsit.patches import space_mailing_addresses

DONATION = "Mit Stewardship Donation"
THANKS = "Mit Correspondence Gift Thank You"
LIST = "Mit Correspondence Mailing List"
MAILING = "Mit Correspondence Postal Mailing"
CAMPAIGN = "Mit Correspondence Email Campaign"
LETTER = "Mit Correspondence Prayer Letter"
NEWSLETTER = "Mit Correspondence Newsletter"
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

	def test_the_due_date_of_a_thank_you_follows_a_corrected_gift_date(self):
		gift = frappe.get_doc(DONATION, give(make_supporter(self.a, 17), days_ago=2))
		doc = frappe.get_doc(THANKS, {"donation": gift.name})
		for days_ago in (6, 1):
			gift.donation_date = add_days(today(), -days_ago)
			gift.save()
			doc.reload()
			self.assertEqual(
				getdate(doc.due_date), getdate(add_days(gift.donation_date, thanks.SETTINGS.thank_days))
			)
		doc.save()
		self.assertEqual(
			getdate(doc.due_date), getdate(add_days(gift.donation_date, thanks.SETTINGS.thank_days))
		)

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
		doc.update({"supporter": second, "amount": 900, "currency": "EUR"})
		doc.save()
		doc.reload()
		self.assertEqual(
			(doc.supporter, doc.supporter_name, doc.amount, doc.currency),
			(first, "Letters Supporter 9", 50, gift.currency),
		)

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

	def make_campaign(self, missionary: str, **values):
		return make(
			{
				"doctype": CAMPAIGN,
				"title": "Letters Due",
				"missionary": missionary,
				"content": "<p>News</p>",
				"status": "Scheduled",
				"scheduled_date": add_to_date(None, hours=-2),
				**values,
			}
		)

	def test_a_letter_that_a_campaign_emailed_is_sent(self):
		_user, missionary = make_missionary("marked")
		make_supporter(missionary, 31, consent_email=1)
		undated = make({"doctype": LETTER, "title": "Letters Undated", "missionary": missionary})
		issue = make(
			{
				"doctype": NEWSLETTER,
				"title": "Letters Issue",
				"missionary": missionary,
				"issue_date": add_days(today(), -3),
			}
		)
		plan = make(
			{
				"doctype": "Mit Correspondence Sending Plan",
				"plan_title": "Letters Monthly",
				"missionary": missionary,
				"piece": "Prayer Letter",
				"frequency": "Monthly",
				"start_on": today(),
			}
		)
		with patch("frappe.sendmail"):
			self.make_campaign(missionary, prayer_letter=undated.name).send_now()
			self.make_campaign(missionary, newsletter=issue.name).send_now()
		undated.reload()
		issue.reload()
		self.assertEqual((undated.status, str(undated.letter_date)), ("Sent", today()))
		self.assertEqual((issue.status, str(issue.issue_date)), ("Sent", add_days(today(), -3)))
		self.assertEqual(str(get_last_sent(plan)), today())

	def test_a_campaign_that_cannot_be_sent_says_why_once(self):
		user, missionary = make_missionary("unsent")
		name = "Aquila & Prisca O'Brien"  # a comment stores these characters in another way
		frappe.db.set_value("Mit Directory Missionaries", missionary, "missionary_name", name)
		campaign = self.make_campaign(missionary)
		reasons = {"reference_doctype": CAMPAIGN, "reference_name": campaign.name, "comment_type": "Comment"}
		send_due_campaigns()
		send_due_campaigns()
		self.assertEqual(
			frappe.get_all("Comment", reasons, pluck="content"),
			[
				"This campaign was not sent. No supporter of Aquila &amp; Prisca O'Brien has an email address"
				" and email consent."
			],
		)
		frappe.set_user(user)
		waiting = {row["label"]: row["count"] for row in get_attention() if row}
		self.assertEqual(waiting["Email campaigns past their send time"], 1)

	def test_a_campaign_that_fails_halfway_emails_each_reader_once(self):
		_user, missionary = make_missionary("halfway")
		for n in (41, 42):
			make_supporter(missionary, n, consent_email=1)
		campaign = self.make_campaign(missionary)
		queued, sendmail, calls = {"reference_name": campaign.name}, frappe.sendmail, []

		def fail_at_the_second(**kwargs):
			calls.append(kwargs)
			if len(calls) == 2:
				raise ConnectionError("The mail server is away")
			return sendmail(**kwargs)

		account = patch.object(EmailAccount, "find_outgoing", return_value=EmailAccount.create_dummy())
		with account, patch("frappe.sendmail", side_effect=fail_at_the_second):
			send_due_campaigns()
			self.assertEqual(frappe.db.count("Email Queue", queued), 0)
			self.assertEqual(frappe.db.get_value(CAMPAIGN, campaign.name, "status"), "Scheduled")
			send_due_campaigns()
		self.assertEqual(frappe.db.count("Email Queue", queued), 2)
		self.assertEqual(frappe.db.get_value(CAMPAIGN, campaign.name, "status"), "Sent")

	def test_a_campaign_goes_out_in_the_hour_it_is_set_for(self):
		job = frappe.get_doc("Scheduled Job Type", {"method": ["like", "%.send_due_campaigns"]})
		job.last_execution = "2026-12-24 08:20:00"
		self.assertEqual(str(job.get_next_execution()), "2026-12-24 09:00:00")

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

	def test_a_letter_that_went_by_post_is_sent(self):
		_user, missionary = make_missionary("posted")
		supporter = make_supporter(missionary, 32, address=True)
		letters = [
			make({"doctype": LETTER, "title": f"Letters Posted {n}", "missionary": missionary}).name
			for n in range(2)
		]
		for name, piece in zip(letters, ("Prayer Letter", "Card"), strict=True):
			posted = {"piece": piece, "prayer_letter": name, "mailing_date": add_days(today(), -2)}
			self.make_mailing(missionary, [supporter], **posted).mark_sent()
		found = [frappe.db.get_value(LETTER, name, ["status", "letter_date"]) for name in letters]
		self.assertEqual(found, [("Sent", getdate(add_days(today(), -2))), ("Draft", None)])

	def make_mailing(self, missionary: str, supporters: list[str], **values):
		return make(
			{
				"doctype": MAILING,
				"mailing_title": "Letters Mailing",
				"missionary": missionary,
				"recipients": [{"supporter": name} for name in supporters],
				**values,
			}
		)

	def make_household(self, missionary: str, supporters: list[str], **values):
		everyone = "Mit Contacts All"
		contacts = [frappe.db.get_value(everyone, {"contact": name}, "name") for name in supporters]
		return make(
			{
				"doctype": "Mit Contacts Household",
				"household_name": "The Letters Family",
				"missionary": missionary,
				"members": [{"member": name} for name in contacts],
				**values,
			}
		)

	def test_a_household_gets_one_piece_at_its_mailing_address(self):
		_user, missionary = make_missionary("household")
		paper = {"media_preference": "Paper"}
		john = make_supporter(missionary, 51, address=True, **paper)
		mary = make_supporter(missionary, 52, **paper)
		alone = make_supporter(missionary, 53, address=True, **paper)
		home = self.make_household(
			missionary, [john, mary], mailing_address="PO Box 9\nOak & 5th", country="Greece"
		)
		doc = self.make_mailing(missionary, [], postage_per_piece=2)
		self.assertEqual(doc.get_recipients(), (3, 0))
		self.assertEqual((doc.piece_count, doc.total_postage), (2, 4))
		family = {
			"name": "The Letters Family",
			"lines": ["PO Box 9", "Oak &amp; 5th", "Greece"],
			"font_size": 9,
		}
		labels = {label["name"]: label for label in doc.get_labels()}
		self.assertEqual(sorted(labels), ["Letters Supporter 53", "The Letters Family"])
		# The table shows the address as lines, and the Member Portal as one line.
		child = "Mit Correspondence Postal Mailing Recipient"
		self.assertEqual(frappe.get_meta(child).get_field("address_display").fieldtype, "Text Editor")
		table = next(
			field
			for section in portal.get_record(MAILING, doc.name)["sections"]
			for field in section["fields"]
			if field["fieldname"] == "recipients"
		)
		self.assertIn("PO Box 9, Oak & 5th, Greece", [row["address_display"] for row in table["rows"]])
		self.assertEqual(labels["The Letters Family"], family)
		self.assertEqual(doc.mark_sent(), 3)
		logged = frappe.get_all(LOG, {"missionary": missionary}, pluck="supporter")
		self.assertCountEqual(logged, [john, mary, alone])

		home.mailing_address = None
		home.save(ignore_permissions=True)
		doc = self.make_mailing(missionary, [john, mary])
		self.assertEqual(doc.piece_count, 2)
		self.assertEqual([label["name"] for label in doc.get_labels()], ["Letters Supporter 51"])

	def test_a_recipient_follows_a_household_until_the_mailing_is_sent(self):
		_user, missionary = make_missionary("moves")
		supporter = make_supporter(missionary, 54, address=True)
		doc = self.make_mailing(missionary, [supporter])
		home = self.make_household(
			missionary, [supporter], mailing_address="PO Box 10, Greece", country="Greece"
		)
		doc.save()
		row = doc.recipients[0]
		self.assertEqual(
			(row.recipient_name, row.address_display), ("The Letters Family", "PO Box 10, Greece")
		)
		row.recipient_name = "John and Mary"
		doc.save()
		self.assertEqual(doc.recipients[0].recipient_name, "John and Mary")
		doc.mark_sent()
		home.mailing_address = "PO Box 11"
		home.save(ignore_permissions=True)
		doc.save()
		self.assertEqual(doc.recipients[0].address_display, "PO Box 10, Greece")

	def test_patch_spaces_the_lines_of_a_stored_mailing_address(self):
		_user, missionary = make_missionary("spaces")
		doc = self.make_mailing(missionary, [make_supporter(missionary, 57, address=True)])
		child = doc.recipients[0].doctype
		frappe.db.set_value(child, doc.recipients[0].name, "address_display", "1 Road<br>Corinth")
		for _run in range(2):
			space_mailing_addresses.execute()
			stored = frappe.db.get_value(child, doc.recipients[0].name, "address_display")
			self.assertEqual(stored, "1 Road<br>\nCorinth")

	def test_a_label_shows_the_address_as_it_is_and_always_fits(self):
		_user, missionary = make_missionary("labels")
		plain, long = (make_supporter(missionary, n, address=True) for n in (55, 56))
		address = frappe.get_doc("Address", frappe.db.get_value("Mit Contacts Supporter", plain, "address"))
		address.update({"address_line2": "Oak & 5th", "phone": "555-0142", "email_id": "home@example.com"})
		address.save(ignore_permissions=True)
		address = frappe.get_doc("Address", frappe.db.get_value("Mit Contacts Supporter", long, "address"))
		address.address_line1 = "In care of the harbour master of Cenchrea, second house after the old bridge"
		address.address_line2 = "Third floor, behind the shop of the tentmakers"
		address.save(ignore_permissions=True)
		doc = self.make_mailing(missionary, [plain, long])
		html = frappe.get_print(MAILING, doc.name, print_format="Mit Postal Mailing Address Labels")
		self.assertIn("<br>Oak &amp; 5th<br>", html)
		self.assertNotIn("555-0142", html)
		self.assertNotIn("home@example.com", html)
		short_label, long_label = doc.get_labels()
		self.assertEqual(short_label["font_size"], 9)
		self.assertLess(long_label["font_size"], 9)
		address.address_line1 = "東京都千代田区丸の内一丁目一番一号教会会館二十五階二五〇一号室"
		address.save(ignore_permissions=True)
		doc.save()
		wide_label = doc.get_labels()[1]
		self.assertLess(wide_label["font_size"], 9, "each character is as wide as two letters")

	def test_a_sent_mailing_can_be_saved_after_a_recipient_asks_for_no_contact(self):
		_user, missionary = make_missionary("nocontact")
		supporter = make_supporter(missionary, 57, address=True)
		doc = self.make_mailing(missionary, [supporter])
		doc.mark_sent()
		frappe.db.set_value("Mit Contacts Supporter", supporter, "status", "Do Not Contact")
		doc.notes = "Two came back"
		doc.save()
		self.assertEqual(frappe.db.get_value(MAILING, doc.name, "notes"), "Two came back")
		doc.recipients = []
		self.assertRaises(frappe.ValidationError, doc.save)
		draft = make({"doctype": MAILING, "mailing_title": "Letters Late", "missionary": missionary})
		draft.append("recipients", {"supporter": supporter})
		self.assertRaises(frappe.ValidationError, draft.save)

	def test_a_missionary_reads_the_emails_written_for_them(self):
		email = {"doctype": "Mit Correspondence Email", "recipient": "written-for@example.com"}
		mine = make({**email, "missionary": self.a, "subject": "Written for them"}).name
		other = make({**email, "missionary": self.b, "subject": "Written for another"}).name
		frappe.set_user(self.user_a)
		listed = frappe.get_list("Mit Correspondence Email", pluck="name")
		self.assertIn(mine, listed)
		self.assertNotIn(other, listed)
		frappe.get_doc("Mit Correspondence Email", mine).check_permission("write")
		self.assertFalse(frappe.has_permission("Mit Correspondence Email", "read", other))

	def test_a_duplicate_starts_without_what_sending_wrote(self):
		sent = {"status": "Sent"}
		dated = {**sent, "sent_on": today()}
		written = {
			"Mit Correspondence Email Campaign": {**sent, "sent_date": today(), "recipients_count": 3},
			"Mit Correspondence Greeting Card": {**dated, "correspondence_log": "LOG-1"},
			"Mit Correspondence Newsletter": sent,
			"Mit Correspondence Postal Mailing": sent,
			"Mit Correspondence Prayer Letter": sent,
			"Mit Correspondence Text Message": {**dated, "recipient_count": 3},
			"Mit Correspondence Gift Thank You": {"status": "Thanked"},
			"Mit Trips Update": sent,
			"Mit Trips Report": {"status": "Final"},
			"Mit Missionary Field Report": sent,
			"Mit Tentmaker Report": sent,
			"Mit Deputation Questionnaire": dated,
			"Mit Deputation Love Offering": {"thank_you_sent": 1},
			"Mit Furlough Field Supply": {"thank_you_sent": 1},
			"Mit Furlough Supporter Visit": {"is_thanked": 1},
			"Mit Contacts Gift in Kind": {"is_thanked": 1, "thanked_on": today()},
		}
		for doctype, values in written.items():
			copy = frappe.copy_doc(frappe.get_doc({"doctype": doctype, **values}), ignore_no_copy=False)
			copy._set_defaults()
			for field, value in values.items():
				self.assertNotEqual(copy.get(field), value, f"{doctype} {field}")
			self.assertTrue(copy.get("status") or "status" not in values, doctype)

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
