# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for church questionnaires: who may read them, their dates, filling answers from past
questionnaires, the Deputation home, and the menu's three groups."""

import json
import os

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from missionsit.mit_deputation.doctype.mit_deputation_questionnaire.mit_deputation_questionnaire import (
	get_question_key,
)
from missionsit.mit_deputation.page.deputation import deputation

QUESTIONNAIRE = "Mit Deputation Questionnaire"
REQUEST = "Mit Deputation Meeting Request"
MENU = os.path.join(os.path.dirname(__file__), "sidebar", "mit_deputation", "mit_deputation.json")


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_missionary(key: str) -> tuple[str, str]:
	user = make(
		{
			"doctype": "User",
			"email": f"quest-{key}@example.com",
			"first_name": f"Quest {key}",
			"send_welcome_email": 0,
			"roles": [{"role": "Missionary"}],
		}
	).name
	return user, make(
		{"doctype": "Mit Directory Missionaries", "missionary_name": f"Quest {key}", "user": user}
	).name


class TestDeputationQuestionnaire(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user_a, cls.a = make_missionary("a")
		cls.user_b, cls.b = make_missionary("b")
		cls.church, cls.other_church = (
			make(
				{
					"doctype": "Mit Directory Church",
					"church_name": f"Quest {kind} Church",
					"status": "Active",
					"visibility": "Public",
				}
			).name
			for kind in ("Baptist", "Bible")
		)

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def questionnaire(self, title: str, questions=(), **values):
		return frappe.get_doc(
			{
				"doctype": QUESTIONNAIRE,
				"questionnaire_title": title,
				"church": self.church,
				"questions": [{"question": q, "answer": a} for q, a in questions],
				**values,
			}
		)

	def test_kept_to_its_missionary(self):
		frappe.set_user(self.user_a)
		doc = self.questionnaire("Quest kept").insert()
		self.assertEqual(doc.missionary, self.a)
		frappe.set_user(self.user_b)
		self.assertNotIn(doc.name, frappe.get_list(QUESTIONNAIRE, pluck="name"))
		self.assertFalse(frappe.has_permission(QUESTIONNAIRE, "read", doc.name))

	def test_dates_and_meeting_request(self):
		frappe.set_user(self.user_a)
		with self.assertRaises(frappe.ValidationError):
			self.questionnaire("Quest dates", received_on=today(), due_on=add_days(today(), -1)).insert()
		request = make({"doctype": REQUEST, "church": self.other_church, "missionary": self.a}).name
		with self.assertRaises(frappe.ValidationError):
			self.questionnaire("Quest request", meeting_request=request).insert()
		doc = self.questionnaire("Quest sent").insert()
		self.assertFalse(doc.sent_on)
		doc.status = "Sent"
		doc.save()
		self.assertEqual(getdate(doc.sent_on), getdate(today()))
		doc.status = "Answering"
		doc.save()
		self.assertFalse(doc.sent_on)

	def test_fill_from_past_answers_uses_only_own_latest_answers(self):
		frappe.set_user(self.user_b)
		self.questionnaire("Quest other", [("How is a person saved?", "Someone else's answer.")]).insert()
		frappe.set_user(self.user_a)
		self.questionnaire("Quest old", [("How is a person saved?", "Old answer.")]).insert()
		self.questionnaire("Quest new", [("How is a person SAVED", "By grace through faith.")]).insert()
		doc = self.questionnaire(
			"Quest to fill",
			[("  how is a person saved?  ", ""), ("A new question?", ""), ("Kept?", "Already answered.")],
		).insert()
		self.assertEqual(doc.fill_from_past_answers(), 1)
		doc.reload()
		self.assertEqual(
			[row.answer or "" for row in doc.questions], ["By grace through faith.", "", "Already answered."]
		)
		self.assertEqual(get_question_key(" What, about. the Bible? "), "what about the bible")

	def test_home_shows_questionnaires_due_within_a_week(self):
		frappe.set_user(self.user_a)
		due = self.questionnaire("Quest due", due_on=add_days(today(), 5)).insert().name
		later = self.questionnaire("Quest later", due_on=add_days(today(), 30)).insert().name
		undated = self.questionnaire("Quest no date").insert().name
		row = next(r for r in deputation.get_attention() if r and r["doctype"] == QUESTIONNAIRE)
		listed = frappe.get_list(QUESTIONNAIRE, filters=row["filters"], pluck="name")
		self.assertEqual(row["count"], len(listed))
		self.assertIn(due, listed)
		self.assertNotIn(later, listed)
		self.assertNotIn(undated, listed)

	def test_home_lists_questionnaires_to_answer_soonest_first(self):
		frappe.set_user(self.user_a)
		later = self.questionnaire(
			"Quest box later", [("One?", "Yes."), ("Two?", "")], due_on=add_days(today(), 20)
		)
		later.insert()
		late = self.questionnaire(
			"Quest box late", received_on=add_days(today(), -9), due_on=add_days(today(), -2)
		)
		late.insert()
		undated = self.questionnaire("Quest box undated").insert()
		self.questionnaire("Quest box sent", status="Sent").insert()
		box = next(s for s in deputation.get_home()["sections"] if s and s["key"] == "questionnaires")
		ours = {late.name, later.name, undated.name}
		rows = {r["name"]: r for r in box["rows"]}
		# Soonest due first, and one with no due date only after every dated one.
		shown = [r["name"] for r in box["rows"] if r["name"] in ours]
		self.assertEqual(shown, [late.name, later.name, undated.name][: len(shown)])
		self.assertGreaterEqual(len(shown), 2)
		self.assertEqual(rows[late.name]["badge"], "Late")
		self.assertIn("1 of 2 answered", rows[later.name]["meta"])
		frappe.set_user(self.user_b)
		box = next(s for s in deputation.get_home()["sections"] if s and s["key"] == "questionnaires")
		self.assertFalse(ours & {r["name"] for r in box["rows"]})

	def test_menu_groups_the_lists_in_three(self):
		with open(MENU) as f:
			items = json.load(f)["items"]
		groups, current = {}, None
		for item in items:
			if item["type"] == "Section Break":
				current = groups.setdefault(item["label"], [])
			elif item["type"] == "Link" and current is not None:
				current.append(item)
		self.assertEqual(list(groups), ["Churches", "On the Road", "Support"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		self.assertIn("Questionnaires", [link["label"] for link in groups["Support"]])
		icons = [link["icon"] for links in groups.values() for link in links]
		self.assertEqual(len(icons), len(set(icons)))
