# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for Prayer Commitments and Prayer Calendars: which days a person prays, the daily reminder, and a
month's calendar from its days to the email to the team."""

from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from missionsit.mit_prayer_wall.doctype.mit_prayer_commitment import mit_prayer_commitment as commitment

REQUEST = "Mit Prayer Request"
COMMITMENT = "Mit Prayer Commitment"
CALENDAR = "Mit Prayer Calendar"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_missionary(key: str) -> tuple[str, str]:
	user = make(
		{
			"doctype": "User",
			"email": f"cover-{key}@example.com",
			"first_name": f"Cover {key}",
			"send_welcome_email": 0,
			"roles": [{"role": "Missionary"}],
		}
	).name
	return user, make(
		{"doctype": "Mit Directory Missionaries", "missionary_name": f"Cover {key}", "user": user}
	).name


def rule(frequency: str, **kwargs) -> SimpleNamespace:
	values = {
		"is_active": 1,
		"start_date": "2026-01-01",
		"end_date": None,
		"weekday": None,
		"day_of_month": 0,
	}
	return SimpleNamespace(**{**values, "frequency": frequency, **kwargs})


def sent_to(sendmail) -> list[str]:
	"""The addresses of this test's people that *sendmail* was called for; the sample data's are left out."""
	return [
		a for c in sendmail.call_args_list for a in c.kwargs["recipients"] if a.startswith("cover-supporter-")
	]


class TestPrayerCoverage(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user_a, cls.a = make_missionary("a")
		cls.user_b, cls.b = make_missionary("b")
		cls.shared = make(
			{
				"doctype": REQUEST,
				"request_title": "Cover Shared",
				"missionary": cls.a,
				"status": "Active",
				"share_with_prayer_team": 1,
			}
		).name
		cls.private = make(
			{
				"doctype": REQUEST,
				"request_title": "Cover Private",
				"missionary": cls.a,
				"status": "Active",
				"share_with_prayer_team": 0,
			}
		).name
		cls.other = make(
			{"doctype": REQUEST, "request_title": "Cover Other", "missionary": cls.b, "status": "Active"}
		).name
		cls.supporters = [
			make(
				{
					"doctype": "Mit Contacts Supporter",
					"full_name": f"Cover Supporter {n}",
					"missionary": cls.a,
					"email": f"cover-supporter-{n}@example.com",
					"consent_email": 1,
					"status": status,
				}
			).name
			for n, status in ((1, "Active"), (2, "Do Not Contact"))
		]
		cls.team = make(
			{
				"doctype": "Mit Prayer Team",
				"team_name": "Cover Team A",
				"missionary": cls.a,
				"is_active": 1,
				"members": [{"supporter": s} for s in cls.supporters],
			}
		).name

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def commitments(self) -> list[str]:
		return frappe.get_all(COMMITMENT, filters={"missionary": self.a}, pluck="name")

	def test_prayer_days(self):
		monday, tuesday = date(2026, 12, 14), date(2026, 12, 15)
		self.assertTrue(commitment.is_prayer_day(rule("Daily"), tuesday))
		self.assertTrue(commitment.is_prayer_day(rule("Weekly", weekday="Monday"), monday))
		self.assertFalse(commitment.is_prayer_day(rule("Weekly", weekday="Monday"), tuesday))
		self.assertTrue(commitment.is_prayer_day(rule("Monthly", day_of_month=31), date(2026, 2, 28)))
		self.assertFalse(commitment.is_prayer_day(rule("Monthly", day_of_month=31), date(2026, 3, 30)))
		ended = rule("Daily")
		ended.end_date = "2026-06-30"
		self.assertFalse(commitment.is_prayer_day(ended, tuesday))

	def test_commitment_belongs_to_its_missionary(self):
		frappe.set_user(self.user_a)
		doc = frappe.get_doc(
			{
				"doctype": COMMITMENT,
				"supporter": self.supporters[0],
				"frequency": "Weekly",
				"weekday": "Friday",
			}
		).insert()
		self.assertEqual(doc.missionary, self.a)
		self.assertEqual(doc.person_name, "Cover Supporter 1")
		self.assertEqual(doc.email, "cover-supporter-1@example.com")
		self.assertEqual(doc.schedule, "Every Friday")
		frappe.set_user(self.user_b)
		self.assertNotIn(doc.name, frappe.get_list(COMMITMENT, pluck="name"))
		self.assertNotIn(self.team, frappe.get_list("Mit Prayer Team", pluck="name"))
		self.assertFalse(frappe.has_permission("Mit Prayer Team", "read", doc=self.team))

	def test_reminder_goes_once_a_day_with_the_shared_requests(self):
		day = getdate(today())
		frappe.db.delete(CALENDAR, {"missionary": self.a})
		for supporter in self.supporters:
			make({"doctype": COMMITMENT, "missionary": self.a, "supporter": supporter, "frequency": "Daily"})
		make(
			{
				"doctype": CALENDAR,
				"missionary": self.a,
				"month": day,
				"days": [{"day": day, "focus": "Cover City", "scripture": "Acts 1:8"}],
			}
		)
		with patch("frappe.sendmail") as sendmail:
			commitment.send_reminders()
			commitment.send_reminders()
		self.assertEqual(sent_to(sendmail), ["cover-supporter-1@example.com"])
		message = next(
			c.kwargs["message"]
			for c in sendmail.call_args_list
			if c.kwargs["reference_name"] in self.commitments()
		)
		self.assertIn("Cover Shared", message)
		self.assertNotIn("Cover Private", message)
		self.assertIn("Cover City (Acts 1:8)", message)

	def test_a_reminder_keeps_a_teams_calendar_and_requests_in_the_team(self):
		frappe.db.savepoint("team_reminder")
		self.addCleanup(frappe.db.rollback, save_point="team_reminder")
		day = getdate(today())
		frappe.db.delete(CALENDAR, {"missionary": self.a})
		other_team = make(
			{"doctype": "Mit Prayer Team", "team_name": "Cover Reminder Team", "missionary": self.a}
		).name
		request = make(
			{
				"doctype": REQUEST,
				"request_title": "Cover Team Matter",
				"missionary": self.a,
				"status": "Active",
				"share_with_prayer_team": 1,
				"prayer_team": self.team,
			}
		).name

		def add_calendar(team: str | None, **values):
			row = {"day": day, **values}
			make(
				{
					"doctype": CALENDAR,
					"missionary": self.a,
					"month": day,
					"prayer_team": team,
					"days": [row],
				}
			)

		def has_focus(team: str | None, text: str) -> bool:
			row = frappe._dict(missionary=self.a, prayer_team=team, person_name="Friend")
			return text in commitment.get_reminder(row, day)

		add_calendar(self.team, prayer_request=request, details="Cover team details")
		self.assertTrue(has_focus(self.team, "Cover team details"))
		for team in (other_team, None, ""):
			self.assertFalse(has_focus(team, "Cover Team Matter"), team)
			self.assertFalse(has_focus(team, "Cover team details"), team)

		# A calendar with no team is for everyone, but not its day for one team's request.
		frappe.db.delete(CALENDAR, {"missionary": self.a})
		add_calendar(None, prayer_request=request, details="Cover picked by hand")
		self.assertTrue(has_focus(self.team, "Cover picked by hand"))
		self.assertFalse(has_focus(other_team, "Cover picked by hand"))
		self.assertFalse(has_focus(None, "Cover picked by hand"))
		add_calendar(other_team, focus="Cover Their Own")
		self.assertTrue(has_focus(other_team, "Cover Their Own"))
		self.assertFalse(has_focus(self.team, "Cover Their Own"))

	def test_calendar_month_and_days(self):
		frappe.set_user(self.user_a)
		doc = frappe.get_doc(
			{
				"doctype": CALENDAR,
				"month": "2026-02-17",
				"days": [
					{"day": "2026-02-10", "focus": "Cover Ten"},
					{"day": "2026-02-02", "focus": "Cover Two"},
				],
			}
		).insert()
		self.assertEqual(str(doc.month), "2026-02-01")
		self.assertEqual(doc.calendar_title, "Prayer calendar, February 2026")
		self.assertEqual([r.focus for r in doc.days], ["Cover Two", "Cover Ten"])
		weeks = doc.get_weeks()
		self.assertEqual(weeks[0][0]["day"], date(2026, 2, 1))
		self.assertEqual(sum(1 for week in weeks for cell in week if cell), 28)
		doc.append("days", {"day": "2026-03-01", "focus": "Cover March"})
		self.assertRaises(frappe.ValidationError, doc.save)
		doc.reload()
		doc.append("days", {"day": "2026-02-03", "focus_type": "Request", "prayer_request": self.other})
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_calendar_fills_from_requests_and_goes_to_the_team(self):
		frappe.set_user(self.user_a)
		month = getdate(today()).replace(day=1)
		doc = frappe.get_doc(
			{
				"doctype": CALENDAR,
				"month": month,
				"prayer_team": self.team,
				"days": [{"day": month, "focus": "Cover First"}],
			}
		).insert()
		self.assertEqual(doc.fill_from_requests(), 1)
		self.assertEqual(doc.fill_from_requests(), 0)
		filled = doc.days[1]
		self.assertEqual((filled.prayer_request, filled.focus), (self.shared, "Cover Shared"))
		self.assertEqual(getdate(filled.day), add_days(month, 1))
		self.assertIn("Cover First", doc.get_html())
		with patch("frappe.sendmail") as sendmail:
			self.assertEqual(doc.send(), 1)
		self.assertEqual(sent_to(sendmail), ["cover-supporter-1@example.com"])
		self.assertEqual(doc.status, "Sent")
		frappe.set_user(self.user_b)
		self.assertNotIn(doc.name, frappe.get_list(CALENDAR, pluck="name"))

	def test_contacts_of_another_missionary_are_refused(self):
		other = make(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": "Cover Supporter B",
				"missionary": self.b,
				"email": "cover-supporter-b@example.com",
			}
		).name
		frappe.set_user(self.user_a)
		steal = frappe.get_doc({"doctype": COMMITMENT, "supporter": other, "frequency": "Daily"})
		self.assertRaises(frappe.ValidationError, steal.insert)
		self.assertIsNone(steal.get("name") and frappe.db.exists(COMMITMENT, steal.name))
		team = frappe.get_doc("Mit Prayer Team", self.team)
		team.append("members", {"supporter": other})
		self.assertRaises(frappe.ValidationError, team.save)
		someone = frappe.get_doc({"doctype": COMMITMENT, "user": self.user_b, "frequency": "Daily"})
		self.assertRaises(frappe.ValidationError, someone.insert)
		mine = frappe.get_doc({"doctype": COMMITMENT, "user": self.user_a, "frequency": "Daily"}).insert()
		self.assertEqual(mine.email, self.user_a)

	def test_shared_requests_follow_the_team(self):
		frappe.set_user("Administrator")
		other_team = make(
			{"doctype": "Mit Prayer Team", "team_name": "Cover Team A2", "missionary": self.a}
		).name
		for_other = make(
			{
				"doctype": REQUEST,
				"request_title": "Cover Other Team",
				"missionary": self.a,
				"status": "Active",
				"prayer_team": other_team,
			}
		).name
		mine = [r.name for r in commitment.get_shared_requests(self.a, self.team)]
		self.assertIn(self.shared, mine)
		self.assertNotIn(for_other, mine)
		self.assertNotIn(self.private, mine)
		self.assertIn(for_other, [r.name for r in commitment.get_shared_requests(self.a, other_team)])
