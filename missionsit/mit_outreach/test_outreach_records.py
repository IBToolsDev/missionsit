# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Outreach lists: a missionary reaches only their own records and links only their own work,
a partner is named after the record it links to, a milestone takes its project's missionary, a campaign
counts its decisions, a decision keeps the days of its follow-ups, the menu has three groups of five lists
and a training session counts the leaders who came."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_outreach.page.outreach.outreach import get_attention, get_home

PROJECT = "Mit Outreach Project"
PARTNER = "Mit Outreach Partner"
CAMPAIGN = "Mit Outreach Campaign"
DECISION = "Mit Outreach Decision"
FOLLOW_UP = "Mit Outreach Follow Up"


def make_project(missionary: str, name: str) -> str:
	return make({"doctype": PROJECT, "project_name": name, "missionary": missionary}).name


class TestOutreachRecords(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_missionary_reaches_only_their_own_outreach(self):
		user, missionary = make_missionary("outreach-own")
		_, other = make_missionary("outreach-other")
		mine = make_project(missionary, "My church plant")
		theirs = make_project(other, "Their church plant")
		frappe.set_user(user)
		names = frappe.get_list(PROJECT, filters={"name": ["in", [mine, theirs]]}, pluck="name")
		self.assertEqual(names, [mine])
		self.assertFalse(frappe.has_permission(PROJECT, "read", theirs))
		group = frappe.get_doc({"doctype": "Mit Outreach Group", "group_name": "My group"}).insert()
		self.assertEqual(group.missionary, missionary)
		decision = frappe.get_doc({"doctype": DECISION, "person_name": "Lydia", "project": theirs})
		self.assertRaises(frappe.PermissionError, decision.insert)

	def test_partner_is_named_after_the_record_it_links_to(self):
		_, missionary = make_missionary("outreach-partner")
		project = make_project(missionary, "Village church plant")
		church = make({"doctype": "Mit Directory Church", "church_name": "Hill Baptist Church"})
		partner = make(
			{
				"doctype": PARTNER,
				"project": project,
				"partner_type": "Church",
				"church": church.name,
				"partner_missionary": missionary,
			}
		)
		self.assertEqual((partner.partner_name, partner.missionary), ("Hill Baptist Church", missionary))
		self.assertIsNone(partner.partner_missionary)
		partner.church = None
		self.assertRaises(frappe.MandatoryError, partner.save)

	def test_milestone_takes_its_projects_missionary(self):
		_, missionary = make_missionary("outreach-milestone")
		project = make_project(missionary, "Milestone church plant")
		milestone = make(
			{"doctype": "Mit Outreach Milestone", "milestone_title": "First baptisms", "project": project}
		)
		self.assertEqual(milestone.missionary, missionary)
		milestone.status = "Done"
		milestone.save()
		self.assertEqual(str(milestone.done_on), frappe.utils.today())

	def test_campaign_counts_its_decisions(self):
		_, missionary = make_missionary("outreach-campaign")
		first, second = (
			make(
				{
					"doctype": CAMPAIGN,
					"campaign_name": name,
					"missionary": missionary,
					"start_date": frappe.utils.today(),
				}
			).name
			for name in ("Harbor nights", "Market nights")
		)
		form = frappe.get_doc(CAMPAIGN, first)
		decisions = [
			make({"doctype": DECISION, "person_name": name, "missionary": missionary, "campaign": first})
			for name in ("Erastus", "Chloe")
		]
		self.assertEqual(frappe.db.get_value(CAMPAIGN, first, "decision_count"), 2)
		form.save()
		self.assertEqual(form.decision_count, 2, "a form opened before the decisions keeps the count")
		decisions[0].campaign = second
		decisions[0].save()
		decisions[1].delete()
		counts = [frappe.db.get_value(CAMPAIGN, name, "decision_count") for name in (first, second)]
		self.assertEqual(counts, [0, 1])

	def make_decision(self, missionary: str, name: str):
		return make(
			{"doctype": DECISION, "person_name": name, "missionary": missionary, "follow_up_by": "Phoebe"}
		)

	def follow_up_days(self, decision: str) -> tuple:
		found = frappe.db.get_value(
			DECISION, decision, ["status", "last_follow_up_on", "next_follow_up_on"], as_dict=True
		)
		return (
			found.status,
			*(str(day) if day else None for day in (found.last_follow_up_on, found.next_follow_up_on)),
		)

	def test_decision_keeps_the_days_of_its_latest_follow_up(self):
		_, missionary = make_missionary("outreach-follow-up")
		decision = self.make_decision(missionary, "Damaris").name
		week_ago, yesterday, today, later = (add_days(nowdate(), days) for days in (-7, -1, 0, 7))
		first = make(
			{
				"doctype": FOLLOW_UP,
				"decision": decision,
				"follow_up_date": week_ago,
				"next_follow_up_on": yesterday,
			}
		)
		self.assertEqual(
			(first.missionary, first.person_name, first.done_by), (missionary, "Damaris", "Phoebe")
		)
		self.assertEqual(self.follow_up_days(decision), ("Following Up", week_ago, yesterday))
		second = make(
			{"doctype": FOLLOW_UP, "decision": decision, "follow_up_date": today, "next_follow_up_on": later}
		)
		self.assertEqual(self.follow_up_days(decision), ("Following Up", today, later))
		second.result = "Asked Not to Return"
		second.save()
		self.assertEqual(self.follow_up_days(decision), ("Following Up", today, None))
		other = self.make_decision(missionary, "Dionysius").name
		second.decision = other
		second.save()
		self.assertEqual(self.follow_up_days(decision), ("Following Up", week_ago, yesterday))
		self.assertEqual(self.follow_up_days(other), ("Following Up", today, None))
		first.delete()
		self.assertEqual(self.follow_up_days(decision), ("Following Up", None, None))

	def test_follow_up_refuses_a_next_day_before_it(self):
		_, missionary = make_missionary("outreach-follow-up-dates")
		follow_up = frappe.get_doc(
			{
				"doctype": FOLLOW_UP,
				"decision": self.make_decision(missionary, "Jason").name,
				"follow_up_date": nowdate(),
				"next_follow_up_on": add_days(nowdate(), -1),
			}
		)
		self.assertRaises(frappe.ValidationError, follow_up.insert)

	def test_missionary_follows_up_only_their_own_decisions(self):
		user, missionary = make_missionary("outreach-follow-up-own")
		_, other = make_missionary("outreach-follow-up-other")
		mine = self.make_decision(missionary, "Lydia").name
		theirs = self.make_decision(other, "Crispus").name
		hidden = make({"doctype": FOLLOW_UP, "decision": theirs}).name
		frappe.set_user(user)
		own = frappe.get_doc(
			{"doctype": FOLLOW_UP, "decision": mine, "next_follow_up_on": nowdate()}
		).insert()
		names = frappe.get_list(FOLLOW_UP, filters={"name": ["in", [own.name, hidden]]}, pluck="name")
		self.assertEqual(names, [own.name])
		self.assertFalse(frappe.has_permission(FOLLOW_UP, "read", hidden))
		self.assertRaises(
			frappe.PermissionError, frappe.get_doc({"doctype": FOLLOW_UP, "decision": theirs}).insert
		)

	def test_missionary_adds_nothing_under_another_missionarys_project(self):
		user, _ = make_missionary("outreach-parent-own")
		_, other = make_missionary("outreach-parent-other")
		theirs = make_project(other, "Their school")
		frappe.set_user(user)
		for fields in (
			{"doctype": "Mit Outreach Milestone", "milestone_title": "First class"},
			{"doctype": PARTNER, "partner_type": "Missionary", "partner_missionary": other},
		):
			self.assertRaises(frappe.PermissionError, frappe.get_doc({**fields, "project": theirs}).insert)

	def test_home_counts_follow_ups_past_their_date(self):
		user, missionary = make_missionary("outreach-follow-up-home")
		for name, days in (("Late", -1), ("Today", 0)):
			make(
				{
					"doctype": FOLLOW_UP,
					"decision": self.make_decision(missionary, name).name,
					"follow_up_date": add_days(nowdate(), -5),
					"next_follow_up_on": add_days(nowdate(), days),
				}
			)
		frappe.set_user(user)
		waiting = {row["label"]: row["count"] for row in get_attention() if row}
		self.assertEqual(waiting["Follow-ups past their date"], 1)
		self.make_decision(missionary, "Unplanned")
		sections = {
			section["key"]: section["rows"] for section in get_home()["sections"] if "rows" in section
		}
		self.assertEqual([row["title"] for row in sections["follow_ups"]], ["Late", "Today"])
		self.assertTrue(sections["follow_ups"][0]["meta"].startswith("Overdue"))
		self.assertFalse(sections["follow_ups"][1]["meta"].startswith("Overdue"))
		self.assertEqual([row["title"] for row in sections["unplanned"]], ["Unplanned"])
		self.assertEqual([row["value"] for row in sections["journey"]], [3, 2, 0, 0])

	def test_home_lists_campaigns_and_training_soonest_first(self):
		user, missionary = make_missionary("outreach-coming-up")
		for days, doctype, fields in (
			(9, CAMPAIGN, {"campaign_name": "Later", "end_date": add_days(nowdate(), 10)}),
			(3, "Mit Outreach Training Session", {"session_title": "Sooner"}),
			(-3, "Mit Outreach Training Session", {"session_title": "Past"}),
		):
			date = "start_date" if doctype == CAMPAIGN else "session_date"
			make({"doctype": doctype, "missionary": missionary, date: add_days(nowdate(), days), **fields})
		frappe.set_user(user)
		coming = next(section for section in get_home()["sections"] if section["key"] == "coming_up")
		self.assertEqual([row["title"] for row in coming["rows"]], ["Sooner", "Later"])

	def test_home_counts_only_what_has_happened(self):
		user, missionary = make_missionary("outreach-so-far")
		project = make_project(missionary, "So far plant")
		activity = {"doctype": "Mit Outreach Activity", "missionary": missionary, "project": project}
		for name, days, people in (("Held", 0, 20), ("Ahead", 5, 0), ("Expected", 9, 300)):
			make(
				{
					**activity,
					"activity_name": name,
					"activity_date": add_days(nowdate(), days),
					"attendance": people,
				}
			)
		frappe.set_user(user)
		home = get_home()
		reached = next(stat for stat in home["stats"] if stat["label"] == "People reached")
		self.assertEqual(reached["value"], 20)
		recent = next(block for block in home["sections"] if block["key"] == "recent")
		self.assertEqual([row["title"] for row in recent["rows"]], ["Held"])
		waiting = {row["label"]: row["count"] for row in home["attention"]}
		self.assertEqual(waiting["Activities with no attendance recorded"], 0)

	def test_home_lists_campaigns_with_no_end_date(self):
		user, missionary = make_missionary("outreach-open-end")
		for name, days, status, end in (
			("Running on", -20, "Running", None),
			("Still ahead", 5, "Planned", None),
			("Never held", -20, "Planned", None),
			("Over", -20, "Running", -10),
		):
			make(
				{
					"doctype": CAMPAIGN,
					"campaign_name": name,
					"missionary": missionary,
					"status": status,
					"start_date": add_days(nowdate(), days),
					"end_date": add_days(nowdate(), end) if end else None,
				}
			)
		frappe.set_user(user)
		block = next(block for block in get_home()["sections"] if block["key"] == "coming_up")
		self.assertEqual([row["title"] for row in block["rows"]], ["Running on", "Still ahead"])

	def test_home_names_the_project_of_an_activity(self):
		user, missionary = make_missionary("outreach-recent")
		project = make_project(missionary, "Harbor chapel")
		activity = {"activity_name": "Bible hour", "project": project, "activity_date": nowdate()}
		make({"doctype": "Mit Outreach Activity", "missionary": missionary, **activity})
		frappe.set_user(user)
		recent = next(section for section in get_home()["sections"] if section["key"] == "recent")
		self.assertIn("Harbor chapel", recent["rows"][0]["meta"])

	def test_menu_has_three_groups_of_five(self):
		groups = {}
		for item in frappe.get_doc("Sidebar", "Outreach").items:
			if item.type == "Section Break":
				groups[item.label] = links = []
			elif groups:
				links.append(item.link_to)
		self.assertEqual(list(groups), ["Plan", "Reach", "Disciple and Train"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		self.assertIn(FOLLOW_UP, groups["Reach"])

	def test_training_session_counts_the_leaders_who_came(self):
		_, missionary = make_missionary("outreach-training")
		_, other = make_missionary("outreach-training-other")
		leaders = [
			make({"doctype": "Mit Outreach National Leader", "leader_name": name, "missionary": owner}).name
			for name, owner in (("Stephanas", missionary), ("Phoebe", missionary), ("Apollos", other))
		]
		session = make(
			{
				"doctype": "Mit Outreach Training Session",
				"session_title": "Leading a house church",
				"missionary": missionary,
				"session_date": frappe.utils.today(),
				"attendees": [
					{"national_leader": leaders[0], "attended": 1},
					{"national_leader": leaders[1], "attended": 0},
				],
			}
		)
		self.assertEqual(session.attendance, 1)
		session.append("attendees", {"national_leader": leaders[2]})
		self.assertRaises(frappe.ValidationError, session.save)
