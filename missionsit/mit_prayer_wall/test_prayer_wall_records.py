# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Prayer Log, Praise Reports and Urgent Prayer Alerts: who sees them, what they change on
the request, and the "I am praying" answer to an alert."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.api import web
from missionsit.mit_prayer_wall.doctype.mit_prayer_alert import mit_prayer_alert
from missionsit.mit_prayer_wall.doctype.mit_prayer_update import mit_prayer_update
from missionsit.patches import date_answered_prayers

REQUEST = "Mit Prayer Request"
LOG = "Mit Prayer Log"
PRAISE = "Mit Prayer Praise Report"
ALERT = "Mit Prayer Alert"
RECIPIENT = "Mit Prayer Alert Recipient"
UPDATE = "Mit Prayer Update"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_missionary(key: str) -> tuple[str, str]:
	user = make(
		{
			"doctype": "User",
			"email": f"pray-{key}@example.com",
			"first_name": f"Pray {key}",
			"send_welcome_email": 0,
			"roles": [{"role": "Missionary"}],
		}
	).name
	return user, make(
		{"doctype": "Mit Directory Missionaries", "missionary_name": f"Pray {key}", "user": user}
	).name


def call(method, **kwargs):
	"""Call a whitelisted method without its rate limit, which needs a web request."""
	return getattr(method, "__wrapped__", method)(**kwargs)


class TestPrayerWallRecords(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user_a, cls.a = make_missionary("a")
		cls.user_b, cls.b = make_missionary("b")
		cls.requests = {
			key: make(
				{
					"doctype": REQUEST,
					"request_title": f"Pray Request {key}",
					"missionary": missionary,
					"status": "Active",
					"wall_status": "Shown",
				}
			).name
			for key, missionary in (("a", cls.a), ("b", cls.b))
		}
		supporters = [
			make(
				{
					"doctype": "Mit Contacts Supporter",
					"full_name": f"Pray Supporter {n}",
					"missionary": cls.a,
					"email": f"pray-supporter-{n}@example.com",
					"consent_email": 1,
					"status": status,
				}
			).name
			for n, status in ((1, "Active"), (2, "Active"), (3, "Do Not Contact"))
		]
		cls.team = make(
			{
				"doctype": "Mit Prayer Team",
				"team_name": "Pray Team A",
				"missionary": cls.a,
				"is_active": 1,
				"members": [{"supporter": s} for s in supporters],
			}
		).name

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_wall_prayer_is_logged_and_counted(self):
		request = self.requests["b"]
		before = frappe.db.get_value(REQUEST, request, "prayed_count") or 0
		frappe.set_user("Guest")
		result = call(web.pray_for, name=request)
		frappe.set_user("Administrator")
		self.assertEqual(result["prayed"], before + 1)
		self.assertTrue(frappe.db.exists(LOG, {"prayer_request": request, "source": "Prayer Wall"}))
		shown = next(r for r in web.get_prayer_wall()["requests"] if r["name"] == request)
		self.assertGreaterEqual(shown["prayed_week"], 1)

	def test_a_form_opened_earlier_keeps_the_later_prayers(self):
		form = frappe.get_doc(REQUEST, self.requests["b"])
		result = call(web.pray_for, name=form.name)
		form.request_text = "Saved after someone prayed."
		form.save()
		self.assertEqual(frappe.db.get_value(REQUEST, form.name, "prayed_count"), result["prayed"])

	def test_an_answered_request_is_dated(self):
		request = make({"doctype": REQUEST, "request_title": "Pray Dated", "missionary": self.a})
		self.assertIsNone(request.date_answered)
		request.status = "Answered"
		request.save()
		self.assertEqual(str(request.date_answered), frappe.utils.today())
		request.status = "Active"
		request.save()
		self.assertIsNone(request.date_answered)
		request.update({"status": "Answered", "date_answered": "2026-01-05"}).save()
		self.assertEqual(str(request.date_answered), "2026-01-05")

	def test_patch_dates_answered_requests(self):
		changed, praised = (
			make(
				{"doctype": REQUEST, "request_title": title, "missionary": self.a, "status": "Answered"}
			).name
			for title in ("Pray Changed", "Pray Praised")
		)
		make(
			{
				"doctype": PRAISE,
				"praise_title": "Praised",
				"missionary": self.a,
				"prayer_request": praised,
				"praise_date": "2026-02-01",
				"story": "Answered.",
			}
		)
		for name in (changed, praised):
			values = {"date_answered": None, "modified": "2026-03-01 08:00:00"}
			frappe.db.set_value(REQUEST, name, values, update_modified=False)
		date_answered_prayers.execute()
		days = [str(frappe.db.get_value(REQUEST, name, "date_answered")) for name in (changed, praised)]
		self.assertEqual(days, ["2026-03-01", "2026-02-01"])

	def test_missionary_sees_and_logs_only_own_requests(self):
		frappe.set_user(self.user_a)
		own = frappe.get_doc({"doctype": LOG, "prayer_request": self.requests["a"]}).insert()
		self.assertEqual(own.missionary, self.a)
		other = frappe.get_doc({"doctype": LOG, "prayer_request": self.requests["b"]})
		self.assertRaises(frappe.PermissionError, other.insert)
		self.assertNotIn(self.requests["b"], frappe.get_list(LOG, pluck="prayer_request"))

	def test_praise_answers_own_request_only(self):
		frappe.set_user(self.user_a)
		other = frappe.get_doc(
			{
				"doctype": PRAISE,
				"praise_title": "Pray Praise B",
				"story": "x",
				"prayer_request": self.requests["b"],
			}
		)
		self.assertRaises(frappe.ValidationError, other.insert)
		frappe.get_doc(
			{
				"doctype": PRAISE,
				"praise_title": "Pray Praise A",
				"story": "<p>Answered.</p>",
				"prayer_request": self.requests["a"],
				"show_on_wall": 1,
			}
		).insert()
		self.assertEqual(frappe.db.get_value(REQUEST, self.requests["a"], "status"), "Answered")
		frappe.set_user("Guest")
		shown = next(r for r in web.get_prayer_wall()["requests"] if r["name"] == self.requests["a"])
		self.assertEqual(shown["praise"], "Answered.")

	def test_alert_goes_to_the_team_and_records_who_prays(self):
		frappe.set_user(self.user_a)
		alert = frappe.get_doc(
			{
				"doctype": ALERT,
				"alert_title": "Pray Alert A",
				"prayer_team": self.team,
				"prayer_request": self.requests["a"],
				"message": "Pray now.",
			}
		).insert()
		frappe.set_user(self.user_b)
		self.assertRaises(frappe.PermissionError, mit_prayer_alert.send_alert, alert.name)

		frappe.set_user(self.user_a)
		with patch("frappe.sendmail") as sendmail:
			self.assertEqual(mit_prayer_alert.send_alert(alert.name), 2)
			self.assertRaises(frappe.ValidationError, mit_prayer_alert.send_alert, alert.name)
		self.assertEqual(
			sorted(c.kwargs["recipients"][0] for c in sendmail.call_args_list),
			["pray-supporter-1@example.com", "pray-supporter-2@example.com"],
		)

		form = frappe.get_doc(ALERT, alert.name)
		key = frappe.db.get_value(RECIPIENT, {"parent": alert.name, "idx": 1}, "response_key")
		logs = frappe.db.count(LOG, {"prayer_request": self.requests["a"]})
		frappe.set_user("Guest")
		call(mit_prayer_alert.praying, key=key)
		self.assertEqual(frappe.db.get_value(ALERT, alert.name, "praying_count") or 0, 0)
		call(mit_prayer_alert.confirm_praying, key=key)
		call(mit_prayer_alert.confirm_praying, key=key)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(ALERT, alert.name, "praying_count"), 1)
		self.assertEqual(frappe.db.count(LOG, {"prayer_request": self.requests["a"]}), logs + 1)
		form.resolution = "A form opened before the answer."
		form.save()
		form.reload()
		self.assertEqual((form.praying_count, [row.is_praying for row in form.recipients]), (1, [1, 0]))

		frappe.set_user(self.user_a)
		mit_prayer_alert.resolve_alert(alert.name, "Released.")
		self.assertEqual(frappe.db.get_value(ALERT, alert.name, "status"), "Resolved")

	def test_alert_refuses_a_request_of_another_missionary(self):
		frappe.set_user(self.user_a)
		alert = frappe.get_doc(
			{
				"doctype": ALERT,
				"alert_title": "Pray Alert Other",
				"prayer_team": self.team,
				"prayer_request": self.requests["b"],
				"message": "Pray now.",
			}
		)
		self.assertRaises(frappe.ValidationError, alert.insert)

	def test_patch_fills_the_missionary_from_the_creator(self):
		from missionsit.patches import fill_prayer_missionary

		frappe.set_user(self.user_a)
		name = frappe.get_doc({"doctype": REQUEST, "request_title": "Pray Unnamed"}).insert().name
		frappe.set_user("Administrator")
		frappe.db.set_value(REQUEST, name, "missionary", None)
		web_request = make({"doctype": REQUEST, "request_title": "Pray From Web", "from_web": 1}).name
		fill_prayer_missionary.execute()
		self.assertEqual(frappe.db.get_value(REQUEST, name, "missionary"), self.a)
		self.assertFalse(frappe.db.get_value(REQUEST, web_request, "missionary"))
		fill_prayer_missionary.execute()
		self.assertEqual(frappe.db.get_value(REQUEST, name, "missionary"), self.a)

	def test_an_alert_emails_only_supporters_with_consent(self):
		frappe.db.savepoint("consent")
		self.addCleanup(frappe.db.rollback, save_point="consent")
		first, second, _do_not_contact = frappe.get_all(
			"Mit Prayer Team Member", {"parent": self.team}, pluck="supporter", order_by="idx"
		)
		frappe.db.set_value("Mit Contacts Supporter", first, {"consent_email": 0, "mobile_no": None})
		alert = make(
			{
				"doctype": ALERT,
				"alert_title": "Pray Consent",
				"missionary": self.a,
				"prayer_team": self.team,
				"message": "Pray now.",
			}
		)
		with patch("frappe.sendmail") as sendmail:
			self.assertEqual(alert.send(), 1)
		sent = sendmail.call_args.kwargs
		self.assertEqual(sent["unsubscribe_params"], {"doctype": "Mit Contacts Supporter", "name": second})

		frappe.db.set_value("Mit Contacts Supporter", second, {"consent_email": 0, "mobile_no": "555-0102"})
		again = frappe.copy_doc(frappe.get_doc(ALERT, alert.name))
		again.update({"status": "Draft", "recipients": []})
		again.insert()
		self.assertRaises(frappe.ValidationError, again.send)
		self.assertEqual(frappe.db.get_value(ALERT, again.name, "status"), "Draft")

	def make_update(self, title: str, **values):
		return make(
			{
				"doctype": UPDATE,
				"update_title": title,
				"missionary": self.a,
				"prayer_team": self.team,
				"body": "<p>The visa came.</p>",
				**values,
			}
		)

	def test_an_update_is_sent_only_by_emailing_the_team(self):
		update = self.make_update("Pray Update")
		update.status = "Sent"
		self.assertRaises(frappe.ValidationError, update.save)
		update.reload()
		frappe.set_user(self.user_a)
		with patch("frappe.sendmail") as sendmail:
			self.assertEqual(mit_prayer_update.send_update(update.name), 2)
		self.assertEqual(
			{call.kwargs["recipients"][0] for call in sendmail.call_args_list},
			{"pray-supporter-1@example.com", "pray-supporter-2@example.com"},
		)
		for sent in sendmail.call_args_list:
			self.assertIn("The visa came.", sent.kwargs["message"])
			self.assertIn("Dear Pray Supporter", sent.kwargs["message"])
			self.assertEqual(sent.kwargs["unsubscribe_params"]["doctype"], "Mit Contacts Supporter")
		update.reload()
		self.assertEqual((update.status, update.sent_count), ("Sent", 2))
		self.assertTrue(update.sent_on)
		again = frappe.copy_doc(update, ignore_no_copy=False)
		self.assertEqual((again.status or "Draft", again.sent_on, again.sent_count or 0), ("Draft", None, 0))

		frappe.set_user(self.user_b)
		self.assertRaises(frappe.PermissionError, mit_prayer_update.send_update, update.name)

	def test_an_update_that_reaches_nobody_stays_a_draft(self):
		frappe.db.savepoint("nobody")
		self.addCleanup(frappe.db.rollback, save_point="nobody")
		update = self.make_update("Pray Nobody")
		members = frappe.get_all("Mit Prayer Team Member", {"parent": self.team}, pluck="supporter")
		frappe.db.set_value("Mit Contacts Supporter", {"name": ["in", members]}, "consent_email", 0)
		no_team = self.make_update("Pray No Team", prayer_team=None)
		empty = self.make_update("Pray Empty", body="<p> </p>")
		with patch("frappe.sendmail") as sendmail:
			for doc in (update, no_team, empty):
				self.assertRaises(frappe.ValidationError, doc.send)
				self.assertEqual(frappe.db.get_value(UPDATE, doc.name, "status"), "Draft")
		sendmail.assert_not_called()

	def test_an_update_goes_to_a_team_of_its_own_missionary(self):
		self.assertRaises(frappe.ValidationError, self.make_update, "Pray Other", missionary=self.b)
		self.assertRaises(
			frappe.ValidationError, self.make_update, "Pray Request", prayer_request=self.requests["b"]
		)
