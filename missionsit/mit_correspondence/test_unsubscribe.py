# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the unsubscribe link in a missionary's emails: what mail programs read, that only a press of the
button changes something, which emails it stops, and the way back."""

import email
from unittest.mock import patch
from urllib.parse import parse_qsl, urlsplit

import frappe
from frappe.email.doctype.email_account.email_account import EmailAccount
from frappe.tests import IntegrationTestCase
from frappe.utils import getdate, today
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request

from missionsit.mit_correspondence.unsubscribe import (
	COMMITMENT,
	PARTICIPANT,
	PARTNER,
	SUBSCRIPTION,
	SUPPORTER,
	get_unsubscribe_options,
	unsubscribe,
)
from missionsit.mit_prayer_wall.doctype.mit_prayer_alert.mit_prayer_alert import get_team_people
from missionsit.mit_prayer_wall.doctype.mit_prayer_commitment.mit_prayer_commitment import send_reminders
from missionsit.mit_trips.doctype.mit_trips_prayer_partner.mit_trips_prayer_partner import (
	get_partners_to_email,
)

CAMPAIGN = "Mit Correspondence Email Campaign"
READER = "unsubscribe-reader@example.com"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_missionary(name: str) -> str:
	return make({"doctype": "Mit Directory Missionaries", "missionary_name": name}).name


def make_supporter(missionary: str, name: str = "Rhoda Reader", address: str = READER) -> str:
	return make(
		{
			"doctype": SUPPORTER,
			"full_name": name,
			"missionary": missionary,
			"email": address,
			"consent_email": 1,
		}
	).name


def get_link(options: dict) -> str:
	return options["email_headers"]["List-Unsubscribe"].strip("<>")


def open_link(link: str, method: str = "GET", **data) -> tuple[str, str]:
	"""Open *link* as a visitor who is not signed in, and return the title and the text of the page."""
	params = {**dict(parse_qsl(urlsplit(link).query)), **data}
	user, before = frappe.session.user, frappe.local.form_dict
	frappe.set_user("Guest")
	frappe.local.form_dict = frappe._dict(params)
	request = Request(EnvironBuilder(method=method).get_environ())
	try:
		with patch.object(frappe.local, "request", request, create=True):
			frappe.call(unsubscribe, **params)
		return frappe.local.message_title, frappe.local.message
	finally:
		frappe.local.form_dict = before
		frappe.local.response = frappe._dict(docs=[])
		frappe.set_user(user)


class TestUnsubscribe(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("unsubscribe")
		self.addCleanup(frappe.db.rollback, save_point="unsubscribe")
		self.missionary = make_missionary("Tryphena of Rome")

	def consent(self, supporter: str) -> int:
		return frappe.db.get_value(SUPPORTER, supporter, "consent_email")

	def make_campaign(self, title: str, **values):
		return make(
			{
				"doctype": CAMPAIGN,
				"title": title,
				"missionary": self.missionary,
				"content": "<p>News</p>",
				**values,
			}
		)

	def test_campaign_email_has_the_link_and_the_headers_of_mail_programs(self):
		make_supporter(self.missionary)
		campaign = self.make_campaign("Unsubscribe Headers")
		with patch.object(EmailAccount, "find_outgoing", return_value=EmailAccount.create_dummy()):
			campaign.send_now()
		sent = frappe.get_last_doc("Email Queue", {"reference_name": campaign.name})
		message = email.message_from_string(sent.message)
		self.assertEqual(message["List-Unsubscribe-Post"], "List-Unsubscribe=One-Click")
		self.assertIsNone(message["X-List-Unsubscribe"])
		self.assertIn("<!--unsubscribe_url-->", sent.message, "the link under the text")
		title, text = open_link(message["List-Unsubscribe"].strip("<>"))
		self.assertEqual(title, "Letters and prayer team emails from Tryphena of Rome")
		self.assertIn(f"{READER} gets these emails.", text)

	def test_the_button_stops_the_campaigns_and_the_way_back_resumes_them(self):
		signup = {
			"doctype": SUBSCRIPTION,
			"missionary": self.missionary,
			"full_name": "Rhoda Reader",
			"email": READER,
		}
		subscription = make(signup)
		subscription.confirm()
		subscription.reload()
		supporter, mailing_list = subscription.supporter, subscription.mailing_list
		frappe.db.set_value(SUPPORTER, supporter, "consent_email", 1)
		campaign = self.make_campaign("Unsubscribe List", mailing_list=mailing_list)
		self.assertEqual(campaign._collect_recipients(), [READER])

		link = get_link(get_unsubscribe_options(SUPPORTER, supporter, READER))
		open_link(link)
		self.assertTrue(self.consent(supporter), "opening the link changes nothing")

		# A mail program's own button sends this, without cookies.
		_title, text = open_link(link, "POST", **{"List-Unsubscribe": "One-Click"})
		self.assertIn(f"{READER} gets no more of these emails.", text)
		subscription.reload()
		self.assertEqual((self.consent(supporter), subscription.status), (0, "Unsubscribed"))
		self.assertFalse(subscription.mailing_list)
		self.assertEqual(campaign._collect_recipients(), [])
		self.assertTrue(
			frappe.db.exists("Comment", {"reference_doctype": SUPPORTER, "reference_name": supporter})
		)

		open_link(link, "POST", again="1")
		self.assertEqual(campaign._collect_recipients(), [READER])

		# They leave, sign up on the web app again, and only then come back to this page.
		open_link(link, "POST")
		again = make({**signup, "status": "Pending"})
		_title, text = open_link(link, "POST", again="1")
		self.assertIn(f"{READER} gets these emails.", text)
		self.assertEqual(self.consent(supporter), 1)
		again.confirm()
		self.assertEqual(campaign._collect_recipients(), [READER])

	def test_a_couple_with_one_address_leaves_together_and_only_this_missionary(self):
		wife, husband = (make_supporter(self.missionary, name) for name in ("Rhoda Reader", "Rufus Reader"))
		other = make_supporter(make_missionary("Tryphosa of Rome"))
		open_link(get_link(get_unsubscribe_options(SUPPORTER, wife, READER)), "POST")
		self.assertEqual([self.consent(name) for name in (wife, husband, other)], [0, 0, 1])

	def test_only_a_link_of_this_site_works(self):
		mine, other = (
			make_supporter(self.missionary),
			make_supporter(self.missionary, address="o@example.com"),
		)
		link = get_link(get_unsubscribe_options(SUPPORTER, mine, READER))
		for changed in ({"name": other}, {"email": "o@example.com"}, {"_signature": ""}, {"_signature": "é"}):
			self.assertEqual(open_link(link, "POST", **changed)[0], "Link not found")
		self.assertEqual([self.consent(mine), self.consent(other)], [1, 1])
		# Only the records that an email goes to have such a link.
		signed = get_link(get_unsubscribe_options("Mit Directory Missionaries", self.missionary, READER))
		self.assertEqual(open_link(signed, "POST")[0], "Link not found")
		frappe.delete_doc(SUPPORTER, mine)
		self.assertIn("not on this list any more", open_link(link, "POST")[1])

	def test_prayer_team_emails_carry_the_link_and_stop_with_the_campaigns(self):
		supporter = make_supporter(self.missionary)
		members = [{"supporter": supporter}, {"user": "Administrator"}]
		team = {"doctype": "Mit Prayer Team", "team_name": "Unsubscribe Team", "members": members}
		about = {"missionary": self.missionary}
		about["prayer_team"] = make({**team, "missionary": self.missionary}).name
		month = getdate(today()).replace(day=1)
		for values in (
			{"doctype": "Mit Prayer Alert", "alert_title": "Pray now", "message": "Pray."},
			{"doctype": "Mit Prayer Update", "update_title": "News", "body": "<p>News</p>"},
			{"doctype": "Mit Prayer Calendar", "month": month, "days": [{"day": month, "focus": "Rome"}]},
		):
			with self.subTest(values["doctype"]), patch("frappe.sendmail") as sendmail:
				make({**values, **about}).send()
				sent = {call.kwargs["recipients"][0]: call.kwargs for call in sendmail.call_args_list}
				self.assertEqual(len(sent), 2)
				# A user of the site has no consent to take back.
				self.assertEqual([to for to, options in sent.items() if "email_headers" in options], [READER])
				link = get_link(sent[READER])
				self.assertEqual(open_link(link)[0], "Letters and prayer team emails from Tryphena of Rome")
		open_link(link, "POST")
		self.assertEqual(self.consent(supporter), 0)
		self.assertNotIn(READER, [person["email"] for person in get_team_people(about["prayer_team"])])

	def test_prayer_reminders_stop(self):
		commitments = [
			make(
				{
					"doctype": COMMITMENT,
					"missionary": self.missionary,
					"person_name": "Rhoda",
					"email": READER,
					"frequency": "Daily",
					"send_reminder": 1,
				}
			).name
			for _n in range(2)
		]
		with patch("frappe.sendmail") as sendmail:
			send_reminders()
		mine = [c.kwargs for c in sendmail.call_args_list if c.kwargs["reference_name"] in commitments]
		self.assertEqual(len(mine), 2)
		title, _text = open_link(get_link(mine[0]), "POST")
		self.assertEqual(title, "Reminders to pray for Tryphena of Rome")
		frappe.db.set_value(COMMITMENT, {"name": ["in", commitments]}, "last_reminded_on", None)
		with patch("frappe.sendmail") as sendmail:
			send_reminders()
		self.assertFalse([c for c in sendmail.call_args_list if READER in c.kwargs["recipients"]])

	def test_trip_updates_stop_also_for_a_form_that_is_open(self):
		trip = make(
			{
				"doctype": "Mit Trips",
				"trip_name": "Cenchreae Trip",
				"missionary": self.missionary,
				"status": "Planning",
			}
		).name
		team = [
			make(
				{
					"doctype": PARTICIPANT,
					"trip": trip,
					"full_name": name,
					"prayer_partners": [{"partner_name": "Rhoda", "email": READER, "send_updates": 1}],
				}
			)
			for name in ("Phoebe", "Quartus")
		]
		partners = get_partners_to_email(trip)
		self.assertEqual([partner.email for partner in partners], [READER])
		form = frappe.get_doc(PARTICIPANT, team[0].name)
		link = get_link(get_unsubscribe_options(PARTNER, partners[0].name, READER))
		self.assertEqual(open_link(link, "POST")[0], "Updates from the trip Cenchreae Trip")
		self.assertEqual(get_partners_to_email(trip), [])
		self.assertRaises(frappe.TimestampMismatchError, form.save)
