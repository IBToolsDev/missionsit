# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Support Goal: the monthly support a missionary needs before leaving for the field.

Progress is never typed in. It is the missionary's pledges that are Promised or Giving, and the active
recurring gifts that pay none of them, each as a monthly amount (missionsit.module_home.commitments). Only
those in the goal's currency count, and the form says how many are left out. It is worked out again whenever a
pledge or a recurring gift is saved or deleted. The Deputation home shows the active goal.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from missionsit.mit_deputation import permissions
from missionsit.module_home import commitments, left_out_text, sum_in_currency

GOAL = "Mit Deputation Support Goal"
LIVE_PLEDGES = ("Promised", "Giving")


class MitDeputationSupportGoal(Document):
	"""A monthly support target and how far the support has come."""

	def onload(self):
		# For the form: the pledges and gifts in other currencies that the progress leaves out.
		left_out = pledge_progress(self.missionary, self.currency)["left_out"]
		self.set_onload("left_out", left_out_text(left_out))

	def validate(self):
		permissions.set_own_missionary(self)
		self.work_out_progress()

	def work_out_progress(self):
		progress = pledge_progress(self.missionary, self.currency)
		self.pledged_monthly = progress["monthly"]
		self.pledge_count = progress["pledges"]
		self.church_pledge_count = progress["church_pledges"]
		self.percent_reached = (
			min(100, round(progress["monthly"] / flt(self.monthly_goal) * 100, 1))
			if flt(self.monthly_goal)
			else 0
		)
		self.last_updated = now_datetime()
		if self.status != "Archived" and flt(self.monthly_goal):
			self.status = "Reached" if progress["monthly"] >= flt(self.monthly_goal) else "Active"


def pledge_progress(missionary: str | None, currency: str | None = None) -> dict:
	"""The missionary's live pledges and recurring gifts in *currency* (the site's own when empty), as monthly
	support, and how many are in another one."""
	if not missionary:
		return {"monthly": 0, "pledges": 0, "church_pledges": 0, "left_out": 0}
	# The goal counts all of them, whoever saves one.
	pledges, recurring = commitments({"missionary": missionary}, LIVE_PLEDGES, read=frappe.get_all)
	currency = currency or frappe.db.get_default("currency")
	counted = [p for p in pledges if p.currency in (None, "", currency)]
	monthly, left_out = sum_in_currency([(r.monthly, r.currency) for r in pledges + recurring], currency)
	return {
		"monthly": round(monthly, 2),
		"pledges": len(counted),
		"church_pledges": sum(1 for p in counted if p.church),
		"left_out": left_out,
	}


def refresh_for_pledge(doc, method=None) -> None:
	"""A pledge or a recurring gift changed: work out its missionary's goals again (doc_events of both)."""
	missionaries = {doc.missionary}
	before = doc.get_doc_before_save() if hasattr(doc, "get_doc_before_save") else None
	if before and before.missionary:
		missionaries.add(before.missionary)
	for missionary in filter(None, missionaries):
		for name in frappe.get_all(
			GOAL, filters={"missionary": missionary, "status": ["!=", "Archived"]}, pluck="name"
		):
			goal = frappe.get_doc(GOAL, name)
			goal.work_out_progress()
			goal.db_update()


@frappe.whitelist(methods=["POST"])
def refresh_progress(name: str) -> dict:
	"""Work out a goal's progress again now. Changes data."""
	goal = frappe.get_doc(GOAL, name)
	goal.check_permission("write")
	goal.work_out_progress()
	goal.db_update()
	return {"pledged_monthly": goal.pledged_monthly, "percent_reached": goal.percent_reached}


def get_permission_query_conditions(user: str) -> str:
	return permissions.query_conditions(GOAL, user)


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	return permissions.has_missionary_permission(doc, user, permission_type)
