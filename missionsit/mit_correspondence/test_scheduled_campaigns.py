# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for scheduled email campaigns: they go out hourly and greet each reader, and one that fails emails nobody,
says why, waits on the Correspondence home and goes out on a later try."""

from unittest.mock import patch

import frappe
from frappe.email.doctype.email_account.email_account import EmailAccount
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime

from missionsit.mit_correspondence.doctype.mit_correspondence_email_campaign import email_campaign_scheduler
from missionsit.mit_correspondence.page.correspondence import correspondence

CAMPAIGN = "Mit Correspondence Email Campaign"
METHOD = f"{email_campaign_scheduler.__name__}.send_due_campaigns"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


class TestScheduledCampaigns(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("scheduled")
		self.addCleanup(frappe.db.rollback, save_point="scheduled")
		# Only the campaigns of these tests are due.
		frappe.db.set_value(CAMPAIGN, {"status": "Scheduled"}, "status", "Draft")
		self.missionary = make(
			{"doctype": "Mit Directory Missionaries", "missionary_name": "Scheduled Silas"}
		).name
		for number, name in enumerate(("Lydia Seller", "Jason Host")):
			self.make_supporter(number, name)

	def make_supporter(self, number: int, name: str, missionary: str | None = None):
		return make(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": name,
				"missionary": missionary or self.missionary,
				"email": f"scheduled-{number}@example.com",
				"consent_email": 1,
			}
		)

	def make_campaign(self, title: str, hours: int = -1, **values):
		return make(
			{
				"doctype": CAMPAIGN,
				"title": title,
				"subject": "News for {first_name}",
				"missionary": self.missionary,
				"content": "<p>Dear {first_name}, news</p>",
				"status": "Scheduled",
				"scheduled_date": add_to_date(now_datetime(), hours=hours),
				**values,
			}
		)

	def run_scheduler(self):
		with patch.object(EmailAccount, "find_outgoing", return_value=EmailAccount.create_dummy()):
			email_campaign_scheduler.send_due_campaigns()

	def get_waiting(self) -> int:
		rows = correspondence.get_attention()
		return sum(row["count"] for row in rows if row["label"] == "Campaigns that could not be sent")

	def test_the_scheduler_looks_each_hour(self):
		events = frappe.get_hooks("scheduler_events", app_name="missionsit")
		self.assertIn(METHOD, events["hourly"])
		self.assertNotIn(METHOD, events["daily"])

	def test_only_a_due_campaign_goes_out_and_greets_each_reader(self):
		due, later = self.make_campaign("Scheduled Due"), self.make_campaign("Scheduled Later", hours=1)
		with patch("frappe.sendmail") as sendmail:
			email_campaign_scheduler.send_due_campaigns()
		sent = {call.kwargs["recipients"][0]: call.kwargs for call in sendmail.call_args_list}
		self.assertEqual(set(sent), {"scheduled-0@example.com", "scheduled-1@example.com"})
		self.assertEqual(sent["scheduled-0@example.com"]["subject"], "News for Lydia")
		self.assertIn("Dear Jason, news", sent["scheduled-1@example.com"]["message"])
		self.assertEqual(due.reload().status, "Sent")
		self.assertEqual(later.reload().status, "Scheduled")

	def test_a_failed_campaign_emails_nobody_says_why_and_is_tried_again(self):
		campaign = self.make_campaign("Scheduled Fails")
		queued = {"reference_doctype": CAMPAIGN, "reference_name": campaign.name}
		sendmail, calls = frappe.sendmail, []

		def fail_at_the_second(**kwargs):
			calls.append(kwargs)
			if len(calls) % 2 == 0:
				raise ValueError("The mail account is <b>full</b>")
			return sendmail(**kwargs)

		errors = frappe.db.count("Error Log", queued)
		with patch("frappe.sendmail", side_effect=fail_at_the_second):
			self.run_scheduler()
			self.assertEqual(frappe.db.count("Email Queue", queued), 0, "the first email is taken back")
			self.run_scheduler()
		self.assertEqual(len(calls), 4)
		campaign.reload()
		self.assertEqual((campaign.status, campaign.send_error), ("Scheduled", "The mail account is full"))
		self.assertEqual(frappe.db.count("Error Log", queued) - errors, 1, "the same reason is logged once")
		self.assertEqual(self.get_waiting(), 1)

		self.run_scheduler()
		campaign.reload()
		self.assertEqual((campaign.status, campaign.recipients_count), ("Sent", 2))
		self.assertFalse(campaign.send_error)
		self.assertEqual(frappe.db.count("Email Queue", queued), 2)
		self.assertEqual(self.get_waiting(), 0)

	def test_one_failed_campaign_does_not_hold_the_next(self):
		alone = make({"doctype": "Mit Directory Missionaries", "missionary_name": "Scheduled Alone"}).name
		nobody = self.make_campaign("Scheduled Nobody", missionary=alone)
		good = self.make_campaign("Scheduled Good")
		self.run_scheduler()
		self.assertIn("have email consent", nobody.reload().send_error)
		self.assertEqual(good.reload().status, "Sent")
