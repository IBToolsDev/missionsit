# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Prayer Log, Praise Reports and Urgent Prayer Alerts: who sees them, what they change on
the request, and the "I am praying" answer to an alert."""

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import get_datetime, today

from missionsit.api import web
from missionsit.mit_prayer_wall.doctype.mit_prayer_alert import mit_prayer_alert
from missionsit.mit_prayer_wall.doctype.mit_prayer_update import mit_prayer_update
from missionsit.patches import fill_answered_dates

REQUEST = "Mit Prayer Request"
LOG = "Mit Prayer Log"
PRAISE = "Mit Prayer Praise Report"
ALERT = "Mit Prayer Alert"
UPDATE = "Mit Prayer Update"
RECIPIENT = "Mit Prayer Alert Recipient"
SEND_SMS = "frappe.core.doctype.sms_settings.sms_settings._send_sms"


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
					"status": status,
					"consent_email": 1,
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

	def test_a_commitment_form_opened_earlier_keeps_the_last_reminder(self):
		commitment = make(
			{
				"doctype": "Mit Prayer Commitment",
				"missionary": self.a,
				"person_name": "Pray Reminded",
				"frequency": "Daily",
				"start_date": today(),
			}
		)
		form = frappe.get_doc(commitment.doctype, commitment.name)
		# As the daily reminders write it.
		frappe.db.set_value(form.doctype, form.name, "last_reminded_on", today(), update_modified=False)
		form.save()
		self.assertEqual(str(frappe.db.get_value(form.doctype, form.name, "last_reminded_on")), today())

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
		self.assertRaises(frappe.PermissionError, other.insert)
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

	def test_update_goes_to_the_team_and_only_then_is_sent(self):
		frappe.set_user(self.user_a)
		update = frappe.get_doc(
			{"doctype": UPDATE, "update_title": "Pray News", "prayer_team": self.team, "body": "<p>News.</p>"}
		).insert()
		update.status = "Sent"
		self.assertRaises(frappe.ValidationError, update.save)
		update.reload()
		with patch("frappe.sendmail") as sendmail:
			self.assertEqual(mit_prayer_update.send_update(update.name), 2)
		self.assertEqual(
			sorted(c.kwargs["recipients"][0] for c in sendmail.call_args_list),
			["pray-supporter-1@example.com", "pray-supporter-2@example.com"],
		)
		self.assertEqual(frappe.db.get_value(UPDATE, update.name, "status"), "Sent")

	def test_nothing_is_sent_when_nobody_can_get_it(self):
		supporters = [
			make({"doctype": "Mit Contacts Supporter", "missionary": self.a, **values}).name
			for values in (
				{"full_name": "Pray Mobile Only", "mobile_no": "555 0101"},
				{"full_name": "Pray No Consent", "email": "pray-no-consent@example.com"},
			)
		]
		team = make(
			{
				"doctype": "Mit Prayer Team",
				"team_name": "Pray Unreachable",
				"missionary": self.a,
				"members": [{"supporter": s} for s in supporters],
			}
		).name
		frappe.set_user(self.user_a)
		alert = frappe.get_doc(
			{"doctype": ALERT, "alert_title": "Pray Nobody", "prayer_team": team, "message": "Pray."}
		).insert()
		update = frappe.get_doc(
			{"doctype": UPDATE, "update_title": "Pray Nobody", "prayer_team": team, "body": "<p>News.</p>"}
		).insert()
		with patch("frappe.sendmail") as sendmail:
			for send, name in (
				(mit_prayer_alert.send_alert, alert.name),
				(mit_prayer_update.send_update, update.name),
			):
				self.assertRaisesRegex(frappe.ValidationError, "No one on the prayer team", send, name)
		sendmail.assert_not_called()
		self.assertEqual(frappe.db.get_value(ALERT, alert.name, "status"), "Draft")
		self.assertEqual(frappe.db.get_value(UPDATE, update.name, "status"), "Draft")

	def test_alert_texts_go_out_in_the_background_and_are_recorded(self):
		contact = {"doctype": "Mit Contacts Supporter", "missionary": self.a}
		both = {"full_name": "Pray Both", "email": "pray-both@example.com", "consent_email": 1}
		people = [{**both, "mobile_no": "555 0102"}, {"full_name": "Pray Texted", "mobile_no": "555 0103"}]
		members = [{"supporter": make({**contact, **person}).name} for person in people]
		team = {"doctype": "Mit Prayer Team", "team_name": "Pray Texts", "missionary": self.a}
		team = make({**team, "members": members}).name
		frappe.db.set_single_value("SMS Settings", "sms_gateway_url", "http://sms.example.com")
		self.addCleanup(frappe.db.set_single_value, "SMS Settings", "sms_gateway_url", None)

		def send(title: str, sms):
			values = {"doctype": ALERT, "alert_title": title, "prayer_team": team, "message": "Pray."}
			alert = frappe.get_doc({**values, "send_by": "Email and SMS"}).insert()
			with patch("frappe.sendmail"), patch("frappe.enqueue") as enqueue, patch(SEND_SMS, sms) as sent:
				self.assertEqual(mit_prayer_alert.send_alert(alert.name), 2)
				sent.assert_not_called()
				self.assertTrue(enqueue.call_args.kwargs["enqueue_after_commit"])
				with patch.object(frappe.db, "commit"):
					mit_prayer_alert.send_texts(alert.name)
			return frappe.get_doc(ALERT, alert.name)

		def fail_second(numbers, *args, **kwargs):
			if numbers == ["555 0103"]:
				raise OSError("gateway")

		frappe.set_user(self.user_a)
		alert = send("Pray Texts", MagicMock())
		self.assertEqual((alert.status, alert.sent_count), ("Sent", 2))
		self.assertEqual([row.reached_by for row in alert.recipients], ["Email, SMS", "SMS"])

		alert = send("Pray One Fails", MagicMock(side_effect=fail_second))
		self.assertEqual(
			(alert.sent_count, [row.reached_by for row in alert.recipients]), (1, ["Email, SMS", ""])
		)
		comments = {"reference_doctype": ALERT, "reference_name": alert.name, "comment_type": "Info"}
		self.assertIn("Pray Texted", frappe.db.get_value("Comment", comments, "content"))

	def test_who_shares_an_email_address_still_gets_a_text(self):
		contact = {"doctype": "Mit Contacts Supporter", "missionary": self.a, "consent_email": 1}
		contact["email"] = "pray-couple@example.com"
		people = {"Pray Ann": "555 0108", "Pray Bob": "555 0109", "Pray Child": "555 0109", "Pray Dan": None}
		members = [
			{"supporter": make({**contact, "full_name": name, "mobile_no": mobile}).name}
			for name, mobile in people.items()
		]
		team = {"doctype": "Mit Prayer Team", "team_name": "Pray Couple", "missionary": self.a}
		team = make({**team, "members": members}).name

		def reach(use_sms: bool) -> list[tuple]:
			found = mit_prayer_alert.get_reachable_people(team, use_sms)
			return [(person["recipient_name"], person["email"], person["mobile_no"]) for person in found]

		ann = ("Pray Ann", contact["email"], "555 0108")
		self.assertEqual(reach(use_sms=True), [ann, ("Pray Bob", None, "555 0109")])
		frappe.clear_messages()
		self.assertEqual(reach(use_sms=False), [ann])
		self.assertFalse(frappe.get_message_log())

	def send_to_mobiles(self, title: str, mobiles: tuple, sms) -> tuple:
		"""Send an alert to people with only a mobile number, with *sms* as the gateway. Returns the alert, and
		how often its job stored what it did."""
		contact = {"doctype": "Mit Contacts Supporter", "missionary": self.a}
		members = [
			{"supporter": make({**contact, "full_name": f"{title} {number}", "mobile_no": number}).name}
			for number in mobiles
		]
		team = {"doctype": "Mit Prayer Team", "team_name": title, "missionary": self.a}
		team = make({**team, "members": members}).name
		frappe.db.set_single_value("SMS Settings", "sms_gateway_url", "http://sms.example.com")
		self.addCleanup(frappe.db.set_single_value, "SMS Settings", "sms_gateway_url", None)
		values = {"doctype": ALERT, "alert_title": title, "prayer_team": team, "message": "Pray."}
		alert = make({**values, "send_by": "Email and SMS", "missionary": self.a})
		with patch("frappe.enqueue"), patch(SEND_SMS, side_effect=lambda *args, **kwargs: sms(alert)):
			alert.send()
			with patch.object(frappe.db, "commit") as commit:
				mit_prayer_alert.send_texts(alert.name)
		return frappe.get_doc(ALERT, alert.name), commit.call_count

	def test_an_alert_that_no_text_reached_is_a_draft_again(self):
		def fail(alert):
			raise OSError("gateway")

		alert, _ = self.send_to_mobiles("Pray Lost", ("555 0104",), fail)
		self.assertEqual((alert.status, alert.sent_count, alert.recipients), ("Draft", 0, []))

	def test_an_alert_can_change_while_its_texts_go_out(self):
		forms = []

		def edit(alert):
			form = frappe.get_doc(ALERT, alert.name)
			form.message = "Pray on."
			forms.append(form.save())

		alert, stored = self.send_to_mobiles("Pray Edited", ("555 0105", "555 0106"), edit)
		self.assertEqual((alert.message, alert.sent_count, stored), ("Pray on.", 2, 2))
		self.assertEqual([row.reached_by for row in alert.recipients], ["SMS", "SMS"])
		# A form that is open reloads by itself only when the alert has a later Modified.
		self.assertGreater(alert.modified, get_datetime(forms[-1].modified))

		def resolve(alert):
			mit_prayer_alert.resolve_alert(alert.name)
			raise OSError("gateway")

		alert, _ = self.send_to_mobiles("Pray Resolved", ("555 0107",), resolve)
		self.assertEqual((alert.status, len(alert.recipients)), ("Resolved", 1))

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
		self.assertRaises(frappe.PermissionError, alert.insert)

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

	def test_an_answered_request_gets_a_date(self):
		request = frappe.get_doc(REQUEST, self.requests["a"])
		request.status = "Answered"
		request.save()
		self.assertEqual(str(request.date_answered), frappe.utils.today())
		request.status = "Active"
		request.save()
		self.assertFalse(request.date_answered)
		frappe.db.set_value(
			REQUEST,
			request.name,
			{"status": "Answered", "date_answered": None, "modified": "2026-01-02 03:04:05"},
			update_modified=False,
		)
		fill_answered_dates.execute()
		self.assertEqual(str(frappe.db.get_value(REQUEST, request.name, "date_answered")), "2026-01-02")

	def test_a_request_takes_only_its_missionarys_team(self):
		request = frappe.get_doc(REQUEST, self.requests["b"])
		request.prayer_team = self.team
		self.assertRaises(frappe.ValidationError, request.save)

	def test_a_second_tap_that_read_the_row_before_the_first_logs_nothing(self):
		alert = frappe.get_doc(
			{
				"doctype": ALERT,
				"alert_title": "Pray Twice",
				"missionary": self.a,
				"prayer_team": self.team,
				"prayer_request": self.requests["a"],
				"message": "Pray.",
			}
		).insert()
		with patch("frappe.sendmail"):
			alert.send()
		stale = mit_prayer_alert._recipient(alert.recipients[0].response_key)
		logs = frappe.db.count(LOG, {"prayer_request": self.requests["a"]})
		with patch.object(mit_prayer_alert, "_recipient", return_value=stale):
			call(mit_prayer_alert.confirm_praying, key="k")
			call(mit_prayer_alert.confirm_praying, key="k")
		self.assertEqual(frappe.db.count(LOG, {"prayer_request": self.requests["a"]}), logs + 1)

	def test_a_church_full_of_people_may_answer_from_one_address(self):
		request = frappe._dict(method="POST", headers={})
		with patch.object(frappe.local, "request", request, create=True):
			frappe.local.request_ip = f"test-{frappe.generate_hash(length=8)}"
			for _n in range(40):
				mit_prayer_alert.confirm_praying(key=None)

	def test_two_missionaries_may_use_one_team_name(self):
		teams = []
		for user in (self.user_a, self.user_b):
			frappe.set_user(user)
			teams.append(
				frappe.get_doc({"doctype": "Mit Prayer Team", "team_name": "Pray Same Name"}).insert()
			)
		self.assertNotEqual(teams[0].name, teams[1].name)
		self.assertTrue(teams[0].meta.show_title_field_in_link)

	def test_a_duplicate_starts_without_the_old_status_and_counts(self):
		for doctype, values in (
			(ALERT, {"status": "Sent", "sent_count": 3, "praying_count": 2, "resolution": "Home"}),
			(REQUEST, {"status": "Answered", "prayed_count": 7}),
			("Mit Prayer Calendar", {"status": "Sent"}),
			("Mit Outreach Campaign", {"decision_count": 1}),
			("Mit Marketplace Listing", {"average_rating": 0.8, "review_count": 1}),
		):
			with self.subTest(doctype=doctype):
				copy = frappe.copy_doc(frappe.get_doc({"doctype": doctype, **values}), ignore_no_copy=False)
				for field, old in values.items():
					self.assertNotEqual(copy.get(field), old, field)
