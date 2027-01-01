# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Need: a need a missionary posts for churches, agencies and supporters to answer.

Every member reads it; only its missionary changes it. Answers come as Responses, and an accepted response
marks the need Met until it is withdrawn.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class MitMarketplaceNeed(Document):
	"""A need a missionary posts for others to answer."""

	def validate(self):
		check_date_order(self, "from_date", "to_date")


def check_date_order(doc, start: str, end: str) -> None:
	"""Refuse *doc*'s *end* date before its *start* date."""
	if doc.get(start) and doc.get(end) and getdate(doc.get(end)) < getdate(doc.get(start)):
		frappe.throw(
			_("{0} cannot be before {1}.").format(_(doc.meta.get_label(end)), _(doc.meta.get_label(start)))
		)
