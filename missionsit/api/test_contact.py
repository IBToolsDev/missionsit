# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for what visitors write on the web app: who gets a message, what a signup for updates sends, and
that a signup counts only once its reader confirms it. No test needs an email account."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.api import contact
from missionsit.api.contact import MESSAGE, SUBSCRIPTION
from missionsit.mit_deputation.test_deputation_log import make, make_missionary

SETTINGS = "Mit Configs Web App Settings"
SUPPORTER = "Mit Contacts Supporter"


class TestContact(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.clear_cache)
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.set_user, "Administrator")
		self.enterContext(patch.object(contact, "_portal_on", return_value=True))
		self.sendmail = self.enterContext(patch.object(frappe, "sendmail"))
		frappe.db.set_single_value(SETTINGS, "notification_email", "office@contact.example")
		self.user, self.missionary = make_missionary("contact")
		profile = {"doctype": "Mit Web App Missionary Profile Page", "missionary": self.missionary}
		make({**profile, "page_title": "Contact Test", "route": "contact-test", "is_published": 1})
		frappe.set_user("Guest")

	def send(self, **values) -> dict:
		message = {
			"sender_name": "Gaius",
			"email": "gaius@contact.example",
			"message": "Come & see.\nIn May?",
		}
		return contact.send_message(**{**message, **values})

	def sign_up(self, email: str = "ann@contact.example") -> dict:
		return contact.sign_up("contact-test", "Ann Reader", email)

	def get_key(self, email: str = "ann@contact.example") -> str:
		"""The key in the link of the last email, which went to *email*."""
		sent = self.sendmail.call_args.kwargs
		self.assertEqual(sent["recipients"], [email])
		return sent["message"].partition("/missions/updates?key=")[2][:24]

	def test_a_message_goes_to_whoever_answers_it(self):
		for slug, missionary, reader in (
			(None, None, "office@contact.example"),
			("contact-test", self.missionary, self.user),
		):
			self.assertEqual(self.send(missionary=slug, subject="A visit"), {"received": 1})
			sent = self.sendmail.call_args.kwargs
			self.assertEqual((sent["recipients"], sent["reply_to"]), ([reader], "gaius@contact.example"))
			self.assertIn("<p>Come &amp; see.</p><p>In May?</p>", sent["message"])
			message = frappe.get_doc(MESSAGE, sent["reference_name"])
			self.assertEqual((message.missionary or None, message.status), (missionary, "New"))
		self.assertRaises(frappe.DoesNotExistError, self.send, missionary="nobody-here")

	def test_a_missionary_writes_to_the_mission_as_a_visitor(self):
		frappe.set_user(self.user)
		self.send()
		name = self.sendmail.call_args.kwargs["reference_name"]
		self.assertFalse(frappe.db.get_value(MESSAGE, name, "missionary"))

	def test_a_message_goes_to_each_notification_email(self):
		frappe.db.set_single_value(
			SETTINGS, "notification_email", "office@contact.example, ed@contact.example"
		)
		self.send()
		recipients = self.sendmail.call_args.kwargs["recipients"]
		self.assertEqual(recipients, ["office@contact.example", "ed@contact.example"])

	def test_a_message_is_kept_when_no_email_can_be_sent(self):
		self.sendmail.side_effect = frappe.OutgoingEmailError
		self.assertEqual(self.send(email="kept@contact.example"), {"received": 1})
		self.assertTrue(frappe.db.exists(MESSAGE, {"email": "kept@contact.example", "status": "New"}))

	def test_a_form_refuses_what_it_cannot_use(self):
		for values in ({"sender_name": " "}, {"email": "gaius"}, {"email": ""}, {"message": ""}):
			self.assertRaises(frappe.ValidationError, self.send, **values)
		# One reader confirms a signup, so it can hold one address.
		for email in ("ann", "ann@contact.example, bob@contact.example", "Ann <ann@contact.example>"):
			self.assertRaises(frappe.ValidationError, self.sign_up, email)
		self.assertEqual(self.send(website_url="x"), {"received": 0})
		with patch.object(contact, "_portal_on", return_value=False):
			self.assertRaises(frappe.ValidationError, self.send)
			self.assertRaises(frappe.ValidationError, self.sign_up)
		self.sendmail.assert_not_called()

	def test_a_blocked_sender_reaches_nobody(self):
		frappe.set_user("Administrator")
		make({"doctype": "Mit Web App Blocked Sender", "sender": "@contact-blocked.example"})
		frappe.set_user("Guest")
		sender = "bad@contact-blocked.example"
		self.assertEqual(self.send(email=sender), {"received": 1})
		self.assertEqual(
			frappe.db.get_value(MESSAGE, {"email": sender}, ["is_spam", "status"]), (1, "Closed")
		)
		self.sign_up(sender)
		self.assertFalse(frappe.db.exists(SUBSCRIPTION, {"email": sender}))
		self.sendmail.assert_not_called()

	def test_a_signup_counts_once_its_reader_confirms_it(self):
		self.assertEqual(self.sign_up(), {"received": 1})
		key = self.get_key()
		reader = {"missionary": self.missionary, "email": "ann@contact.example"}
		self.assertEqual(contact.get_subscription(key)["status"], "Pending")
		self.assertFalse(frappe.db.exists(SUPPORTER, reader))

		self.assertEqual(contact.change_subscription(key, 1)["status"], "Confirmed")
		self.assertEqual(frappe.db.get_value(SUPPORTER, reader, "consent_email"), 1)
		self.assertEqual(contact.change_subscription(key, 1)["status"], "Confirmed")
		self.assertEqual(contact.change_subscription(key, 0)["status"], "Unsubscribed")
		self.assertEqual(frappe.db.get_value(SUPPORTER, reader, "consent_email"), 0)
		self.assertEqual(contact.change_subscription(key, 1)["status"], "Confirmed")
		self.assertFalse(frappe.db.get_value(SUBSCRIPTION, {"subscription_key": key}, "unsubscribed_on"))

	def test_a_reader_who_says_no_gets_no_more_emails(self):
		"""Also when they say so before they confirm, and when two supporters share the address."""
		reader = {"missionary": self.missionary, "email": "ann@contact.example"}
		frappe.set_user("Administrator")
		for full_name in ("Ann Reader", "Bob Reader"):
			make({"doctype": SUPPORTER, **reader, "full_name": full_name, "consent_email": 1})
		frappe.set_user("Guest")

		def count_consents() -> int:
			return frappe.db.count(SUPPORTER, {**reader, "consent_email": 1})

		self.sign_up()
		key = self.get_key()
		self.assertEqual(count_consents(), 2)
		contact.change_subscription(key, 0)
		self.assertEqual(count_consents(), 0)
		contact.change_subscription(key, 1)
		self.assertEqual(count_consents(), 1)
		contact.change_subscription(key, 0)
		self.assertEqual(count_consents(), 0)

	def test_every_signup_gets_the_same_answer(self):
		answers = [self.sign_up(), self.sign_up()]
		key = self.get_key()
		contact.change_subscription(key, 1)
		answers.append(self.sign_up())
		self.assertEqual(self.get_key(), key)
		self.assertIn("You get updates", self.sendmail.call_args.kwargs["subject"])
		contact.change_subscription(key, 0)
		answers.append(self.sign_up())
		self.assertEqual(answers, [{"received": 1}] * 4)
		self.assertNotEqual(self.get_key(), key)
		self.assertEqual(contact.get_subscription(key)["status"], "Pending", "an older link still works")

	def test_an_unknown_key_opens_nothing(self):
		for key in ("", "nothing"):
			self.assertRaises(frappe.DoesNotExistError, contact.get_subscription, key)
			self.assertRaises(frappe.DoesNotExistError, contact.change_subscription, key, 1)

	def test_a_signup_says_when_no_email_can_be_sent(self):
		self.sendmail.side_effect = frappe.OutgoingEmailError
		self.assertRaisesRegex(frappe.ValidationError, "cannot send emails", self.sign_up)
