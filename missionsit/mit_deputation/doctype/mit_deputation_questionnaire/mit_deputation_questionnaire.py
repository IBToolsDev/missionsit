# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Questionnaire: the doctrinal or missions questions a church asks before it votes on support.

It keeps the church's questions, the missionary's answers, the files each side sent, when it came, when it is
due and when it went back. Many churches ask the same questions, so Fill from Past Answers copies the
missionary's latest answer to the same question from another of their questionnaires. A questionnaire belongs
to one missionary (missionsit.mit_deputation.permissions), and one due within a week shows on the Deputation
home.
"""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

from missionsit.mit_deputation import permissions

QUESTIONNAIRE = "Mit Deputation Questionnaire"
QUESTION = "Mit Deputation Questionnaire Question"
REQUEST = "Mit Deputation Meeting Request"
GONE_BACK = ("Sent", "Approved", "Declined")


class MitDeputationQuestionnaire(Document):
	"""One church's questionnaire and the answers to it."""

	def validate(self):
		permissions.set_own_missionary(self)
		if self.received_on and self.due_on and getdate(self.due_on) < getdate(self.received_on):
			frappe.throw(_("The Due date is before the Received date."))
		if self.meeting_request:
			church, missionary = frappe.db.get_value(REQUEST, self.meeting_request, ["church", "missionary"])
			if missionary != self.missionary or church != self.church:
				frappe.throw(_("Choose a meeting request with the same church and missionary."))
		if self.status in GONE_BACK:
			self.sent_on = self.sent_on or today()
		else:
			self.sent_on = None

	@frappe.whitelist()
	def fill_from_past_answers(self) -> int:
		"""Fill each empty answer with the latest answer to the same question in another of the missionary's
		questionnaires, save, and return how many were filled."""
		self.check_permission("write")
		empty = [row for row in self.questions if not (row.answer or "").strip()]
		if not empty:
			return 0
		past = get_past_answers(self.missionary, exclude=self.name)
		filled = 0
		for row in empty:
			answer = past.get(get_question_key(row.question))
			if answer:
				row.answer, filled = answer, filled + 1
		if filled:
			self.save()
		return filled


def get_question_key(question: str | None) -> str:
	"""*question* in lower case with its spacing and punctuation dropped, so the same question matches."""
	return re.sub(r"[^\w]+", " ", (question or "").lower()).strip()


def get_past_answers(missionary: str, exclude: str | None = None) -> dict[str, str]:
	"""The latest answer of *missionary* to each question, from their questionnaires but *exclude*. The
	latest is by the day the questionnaire went back, or else came, not by when it was last saved."""
	parents = frappe.get_all(
		QUESTIONNAIRE,
		filters={"missionary": missionary, "name": ["!=", exclude or ""]},
		fields=["name", "sent_on", "received_on", "creation"],
	)
	parents.sort(key=lambda p: (p.sent_on or p.received_on or p.creation.date(), p.creation))
	age = {p.name: number for number, p in enumerate(parents)}
	if not parents:
		return {}
	rows = frappe.get_all(
		QUESTION,
		filters={"parent": ["in", list(age)], "parenttype": QUESTIONNAIRE, "answer": ["is", "set"]},
		fields=["parent", "question", "answer"],
		order_by="idx asc",
	)
	rows.sort(key=lambda r: age[r.parent])
	return {get_question_key(r.question): r.answer for r in rows if (r.answer or "").strip()}


def get_permission_query_conditions(user: str) -> str:
	return permissions.query_conditions(QUESTIONNAIRE, user)


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	return permissions.has_missionary_permission(doc, user, permission_type)
