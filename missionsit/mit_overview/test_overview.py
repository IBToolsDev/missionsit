# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Overview home and menu: Coming up gathers dates from every module and shows a repeating
meeting's next time once, the Outreach trends count decisions and baptisms, every trend the page offers
can be read, every waiting row names its module, and the fixed menu groups have five links each."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_overview.page.overview import overview

DECISION = "Mit Outreach Decision"


def make_decision(missionary: str, name: str, **fields):
	return make(
		{
			"doctype": DECISION,
			"missionary": missionary,
			"person_name": name,
			"decision_date": today(),
			"decision_type": "Salvation",
			**fields,
		}
	)


class TestOverview(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_coming_up_gathers_dates_from_the_modules(self):
		user, missionary = make_missionary("overview-dates")
		_, other = make_missionary("overview-dates-other")
		soon = add_days(today(), 3)
		church = make({"doctype": "Mit Directory Church", "church_name": "Overview Church"}).name
		conference = {"doctype": "Mit Deputation Missions Conference", "church": church, "start_date": soon}
		for owner, name, status in (
			(missionary, "Mine", "Confirmed"),
			(missionary, "Declined", "Declined"),
			(other, "Theirs", "Confirmed"),
		):
			make({**conference, "missionary": owner, "conference_name": name, "status": status})
		meeting = {"doctype": "Mit Prayer Meeting", "missionary": missionary, "status": "Planned"}
		began = f"{add_days(today(), -5)} 19:00:00"
		make({**meeting, "meeting_title": "Weekly", "starts_on": began, "repeats": "Weekly"})
		make({**meeting, "meeting_title": "Past", "starts_on": began, "repeats": "Once"})
		make_decision(missionary, "Lydia", status="Following Up", next_follow_up_on=soon)
		make_decision(missionary, "Demas", status="Lost Contact", next_follow_up_on=soon)
		frappe.set_user(user)
		found = {(i["kind"], i["title"], getdate(i["date"])) for i in overview.get_coming_up()}
		self.assertEqual(
			found,
			{
				("Conference starts", "Mine", getdate(soon)),
				("Prayer meeting", "Weekly", getdate(add_days(today(), 2))),
				("Outreach follow-up", "Lydia", getdate(soon)),
			},
		)

	def test_trip_meeting_is_coming_up(self):
		trip = make({"doctype": "Mit Trips", "trip_name": "Overview trip", "status": "Planning"}).name
		meeting = make(
			{
				"doctype": "Mit Trips Meeting",
				"title": "Overview packing night",
				"trip": trip,
				"status": "Planned",
				"starts_on": f"{add_days(today(), 1)} 18:00:00",
			}
		)
		names = [i["name"] for i in overview.get_calendar(14) if i["kind"] == "Trip meeting"]
		self.assertIn(meeting.name, names)

	def test_outreach_trends_count_the_readers_own(self):
		user, missionary = make_missionary("overview-trend")
		make_decision(missionary, "Lydia")
		make_decision(missionary, "Crispus", decision_type="Rededication")
		make(
			{
				"doctype": "Mit Outreach Baptism",
				"missionary": missionary,
				"person_name": "Lydia",
				"baptism_date": today(),
			}
		)
		frappe.set_user(user)
		decisions = overview.get_trend("outreach", "decisions")
		self.assertEqual((decisions["values"][-1], decisions["total"]), (2, 2))
		self.assertEqual(overview.get_trend("outreach", "types")["total"], 2)
		self.assertEqual(overview.get_trend("outreach", "baptisms")["total"], 1)

	def test_support_counts_one_currency_and_says_so(self):
		user, missionary = make_missionary("overview-support")
		frappe.db.set_value(
			"Mit Directory Missionaries", missionary, {"full_support_target": 200, "currency": "USD"}
		)
		supporter = make(
			{"doctype": "Mit Contacts Supporter", "full_name": "Giver", "missionary": missionary}
		)
		pledge = {"doctype": "Mit Stewardship Pledge", "supporter": supporter.name, "missionary": missionary}
		for amount, currency in ((50, "USD"), (9000, "KES")):
			make(
				{**pledge, "amount": amount, "currency": currency, "status": "Giving", "start_date": today()}
			)
		frappe.set_user(user)
		self.addCleanup(frappe.set_user, "Administrator")
		support = overview.get_support()
		self.assertEqual((support["committed"], support["percent"], support["currency"]), (50, 25, "USD"))
		self.assertIn("1 amount ", support["note"])

	def test_a_card_opens_the_records_it_counted(self):
		for name in overview.CARDS:
			with self.subTest(card=name):
				card = overview.card_payload(name)
				if card["function"] == "Count":
					found = frappe.get_list(
						card["document_type"], filters=card["filters"], limit_page_length=0
					)
					self.assertEqual(len(found), card["value"])
		self.assertEqual(overview.card_payload("Open Tasks")["filters"], {"status": "Open"})

	def test_pledges_committed_counts_pledges_and_adds_up_no_amounts(self):
		_, missionary = make_missionary("overview-pledges")
		before = overview.card_payload("Pledges Committed")["value"]
		supporter = make(
			{"doctype": "Mit Contacts Supporter", "full_name": "Pledger", "missionary": missionary}
		)
		for amount, currency, status in (
			(50, "USD", "Giving"),
			(9000, "KES", "Promised"),
			(5, "USD", "Ended"),
		):
			make(
				{
					"doctype": "Mit Stewardship Pledge",
					"supporter": supporter.name,
					"missionary": missionary,
					"amount": amount,
					"currency": currency,
					"status": status,
					"start_date": today(),
				}
			)
		self.assertEqual(overview.card_payload("Pledges Committed")["value"], before + 2)

	def test_the_donations_card_adds_up_one_currency_and_says_so(self):
		user, missionary = make_missionary("overview-donations")
		supporter = make(
			{"doctype": "Mit Contacts Supporter", "full_name": "Giver of two", "missionary": missionary}
		).name
		gift = {"doctype": "Mit Stewardship Donation", "supporter": supporter, "missionary": missionary}
		for amount, currency in ((40, "USD"), (2.5, "USD"), (9000, "KES")):
			make({**gift, "amount": amount, "currency": currency, "donation_date": today()})
		frappe.set_user(user)
		card = overview.card_payload("Donations")
		self.assertEqual((card["value"], card["currency"]), (42.5, "USD"))
		self.assertIn("1 amount ", card["note"])

	def test_every_trend_on_the_menu_can_be_read(self):
		for subject in overview.TRENDS_MENU:
			for view in subject["views"]:
				with self.subTest(trend=(subject["key"], view["key"])):
					trend = overview.get_trend(subject["key"], view["key"])
					self.assertEqual(len(trend["labels"]), len(trend["values"]))

	def test_every_waiting_row_names_its_module(self):
		rows = overview.get_attention()
		tiles = {tile["sidebar"] for tile in overview.get_shortcuts()} | {"Overview"}
		self.assertGreater(len(rows), 20)
		for row in rows:
			self.assertTrue(row["module"] and row["page"], row["label"])
			self.assertIn(row["sidebar"], tiles)

	def test_fixed_menu_groups_have_five_links(self):
		groups = {}
		for item in frappe.get_doc("Sidebar", "Overview").items:
			if item.type == "Section Break":
				groups[item.label] = links = []
			elif groups:
				links.append(item.link_to)
		self.assertEqual(
			{label: len(links) for label, links in groups.items()},
			{"Needs Attention": 0, "Coming Up": 5, "Support": 5},
		)
