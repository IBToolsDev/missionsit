# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Outreach lists: a missionary reaches only their own records and links only their own work,
a partner is named after the record it links to, a milestone takes its project's missionary, a campaign
counts its decisions and a training session counts the leaders who came."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_outreach.page.outreach import outreach as home

PROJECT = "Mit Outreach Project"
PARTNER = "Mit Outreach Partner"
CAMPAIGN = "Mit Outreach Campaign"
DECISION = "Mit Outreach Decision"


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

	def test_home_shows_a_campaign_without_an_end_date_and_counts_no_later_activity(self):
		user, missionary = make_missionary("outreach-ahead")
		make(
			{
				"doctype": CAMPAIGN,
				"campaign_name": "Tent week",
				"missionary": missionary,
				"start_date": add_days(today(), 3),
			}
		)
		project = make(
			{
				"doctype": PROJECT,
				"project_name": "A quiet school",
				"missionary": missionary,
				"status": "Active",
			}
		).name
		make(
			{
				"doctype": "Mit Outreach Activity",
				"activity_name": "Next month",
				"missionary": missionary,
				"project": project,
				"activity_date": add_days(today(), 30),
			}
		)
		frappe.set_user(user)
		page = home.get_home()
		sections = {s["key"]: s for s in page["sections"] if s}
		self.assertEqual([row["title"] for row in sections["campaigns"]["rows"]], ["Tent week"])
		waiting = {row["label"]: row["count"] for row in home.get_attention() if row}
		self.assertEqual(waiting["Activities with no attendance recorded"], 0)
		quiet = [count for label, count in waiting.items() if "nothing logged" in label]
		self.assertEqual(quiet, [1])
		self.assertNotIn("1 gatherings", page["headline"])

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
