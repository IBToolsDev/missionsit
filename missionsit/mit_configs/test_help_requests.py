# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for Help Requests: a missionary reaches only the requests they asked and cannot write the answer,
an answer moves the request on and tells who asked, a good answer becomes a draft FAQ question once, and
the Configs home and menu show the requests."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from missionsit.mit_configs.doctype.mit_configs_help_request.mit_configs_help_request import make_faq
from missionsit.mit_configs.page.configs.configs import get_attention, get_home
from missionsit.mit_deputation.test_deputation_log import make_missionary

REQUEST = "Mit Configs Help Request"
FAQ = "Mit Configs Faq"
ANSWER = "<p>Open Furlough.</p>"


def ask(user: str, question: str = "How do I plan it?", **fields):
	"""A request that *user* asked as themselves."""
	frappe.set_user(user)
	request = frappe.get_doc({"doctype": REQUEST, "question": question, "about": "Furlough", **fields})
	request.insert()
	frappe.set_user("Administrator")
	return request


class TestHelpRequests(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_missionary_reaches_only_what_they_asked(self):
		user, missionary = make_missionary("help-own")
		other, _ = make_missionary("help-other")
		mine, theirs = ask(user), ask(other)
		self.assertEqual((mine.asked_by, mine.missionary, mine.status), (user, missionary, "New"))
		frappe.set_user(user)
		names = frappe.get_list(REQUEST, filters={"name": ["in", [mine.name, theirs.name]]}, pluck="name")
		self.assertEqual(names, [mine.name])
		self.assertFalse(frappe.has_permission(REQUEST, "read", theirs.name))
		pretend = frappe.get_doc({"doctype": REQUEST, "question": "As someone else", "asked_by": other})
		self.assertRaises(frappe.PermissionError, pretend.insert)

	def test_user_with_no_missionary_record_can_ask(self):
		user, missionary = make_missionary("help-no-record")
		frappe.db.set_value("Mit Directory Missionaries", missionary, "user", None)
		request = ask(user)
		self.assertIsNone(request.missionary)
		frappe.set_user(user)
		self.assertTrue(frappe.has_permission(REQUEST, "write", request.name))

	def test_missionary_cannot_write_the_answer(self):
		user, _ = make_missionary("help-answer-own")
		self.assertFalse(ask(user, answer=ANSWER).answer)
		request = ask(user)
		frappe.set_user(user)
		request.answer = ANSWER
		request.save()
		request.reload()
		self.assertEqual((request.answer, request.status), (None, "New"))
		request.status = "Answered"
		self.assertRaises(frappe.ValidationError, request.save)

	def test_answer_moves_the_request_on_and_tells_who_asked(self):
		user, _ = make_missionary("help-answer")
		request = ask(user)
		told = {"for_user": user, "document_type": REQUEST, "document_name": request.name}
		request.reload()
		request.answer = ANSWER
		request.save()
		self.assertEqual(
			(request.status, request.answered_by, str(request.answered_on)),
			("Answered", "Administrator", today()),
		)
		self.assertEqual(frappe.db.count("Notification Log", told), 1)
		frappe.set_user(user)
		own = frappe.get_doc(REQUEST, request.name)
		own.update({"status": "New", "details": "It did not help."})
		own.save()
		self.assertEqual((own.status, own.answer), ("New", ANSWER))
		self.assertEqual(frappe.db.count("Notification Log", told), 1)

	def test_answer_becomes_a_draft_faq_question_once(self):
		user, _ = make_missionary("help-faq")
		request = ask(user, details="My own dates")
		self.assertRaises(frappe.ValidationError, make_faq, request.name)
		request.reload()
		request.answer = ANSWER
		request.save()
		frappe.set_user(user)
		self.assertRaises(frappe.PermissionError, make_faq, request.name)
		frappe.set_user("Administrator")
		faq = frappe.get_doc(FAQ, make_faq(request.name))
		self.assertEqual(
			(faq.question, faq.category, faq.answer, faq.is_published),
			(request.question, "Furlough", ANSWER, 0),
		)
		self.assertRaises(frappe.ValidationError, make_faq, request.name)

	def test_home_shows_the_requests(self):
		user, _ = make_missionary("help-home")
		request = ask(user, "Where is my list?")
		waiting = {row["doctype"]: row["count"] for row in get_attention() if row}
		self.assertGreaterEqual(waiting[REQUEST], 1)
		frappe.set_user(user)
		self.assertNotIn(REQUEST, {row["doctype"] for row in get_attention() if row})
		home = get_home()
		sections = {section["key"]: section.get("rows") for section in home["sections"] if section}
		self.assertEqual([row["name"] for row in sections["help_requests"]], [request.name])
		self.assertIn(REQUEST, {action.get("doctype") for action in home["actions"] if action})

	def test_menu_has_three_groups_of_five(self):
		groups, icons = {}, []
		for item in frappe.get_doc("Sidebar", "Configs").items:
			if item.type == "Section Break":
				groups[item.label] = links = []
			elif groups:
				links.append(item.link_to)
				icons.append(item.icon)
		self.assertEqual(list(groups), ["People and Prayer", "Field and Travel", "Office and Help"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		self.assertEqual(len(icons), len(set(icons)))
		self.assertIn(REQUEST, groups["Office and Help"])
