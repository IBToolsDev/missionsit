# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Help Request: a question to the office about using MissionsIT, and its answer.

A Missionary reaches only the requests they asked themselves. The scope is the user, not the Missionary
record, so that someone whose record is not set up yet can still ask. Only admins write the answer
(permission level 1). The person who asked gets a bell notice when it is answered, and a good answer can
become a draft FAQ question for everyone.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import escape_html, strip_html, today

from missionsit.missionary_scope import MISSIONARY, is_new, missionary_for

REQUEST = "Mit Configs Help Request"
FAQ = "Mit Configs Faq"
# What a request is about: the FAQ category its question goes under. Any other goes under Other.
FAQ_CATEGORIES = {"Deputation": "Deputation", "Tentmaker": "Tentmaking", "Furlough": "Furlough"}


class MitConfigsHelpRequest(Document):
	"""A question to the office about using MissionsIT, and its answer."""

	@property
	def has_answer(self) -> bool:
		return bool(strip_html(self.answer or "").strip())

	def validate(self):
		self.missionary = frappe.db.get_value(MISSIONARY, {"user": self.asked_by}, "name")
		if self.has_value_changed("answer"):
			self.record_answer()
		if self.status == "Answered" and not self.has_answer:
			frappe.throw(_("Write the answer before you mark the request Answered."))

	def record_answer(self) -> None:
		"""Note who answered and when, and move a New request on to Answered."""
		if not self.has_answer:
			self.answered_by = self.answered_on = None
			return
		self.answered_by = self.answered_by or frappe.session.user
		self.answered_on = self.answered_on or today()
		if self.status == "New":
			self.status = "Answered"

	def on_update(self):
		before = self.get_doc_before_save()
		if before and self.has_answer and before.answer != self.answer:
			self.tell_asker()

	def tell_asker(self) -> None:
		"""Leave the person who asked a bell notice, unless they wrote the answer themselves."""
		if self.asked_by == frappe.session.user:
			return
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"type": "Alert",
				"for_user": self.asked_by,
				"subject": _("Your question was answered: {0}").format(escape_html(self.question)),
				"document_type": self.doctype,
				"document_name": self.name,
			}
		).insert(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def make_faq(name: str) -> str:
	"""Copy the question and answer of the request *name* into a draft FAQ question, and return its name.
	The details, the screenshot and who asked stay on the request."""
	request = frappe.get_doc(REQUEST, name)
	request.check_permission("write")
	if request.faq:
		frappe.throw(_("This request already has an FAQ question."))
	if not request.has_answer:
		frappe.throw(_("Write the answer first."))
	faq = frappe.get_doc(
		{
			"doctype": FAQ,
			"question": request.question,
			"category": FAQ_CATEGORIES.get(request.about, "Other"),
			"answer": request.answer,
			"is_published": 0,
		}
	).insert()
	request.db_set("faq", faq.name)
	return faq.name


def asked_conditions(user: str | None = None, doctype: str | None = None) -> str:
	"""permission_query_conditions: a Missionary's own requests."""
	user = user or frappe.session.user
	if missionary_for(user) is None:
		return ""
	return f"`tab{REQUEST}`.`asked_by` = {frappe.db.escape(user)}"


def has_asked_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: a Missionary reads and changes only the requests they asked."""
	user = user or frappe.session.user
	if missionary_for(user) is None:
		return True
	if not doc.get("asked_by"):
		return is_new(doc, ptype)
	return doc.asked_by == user
