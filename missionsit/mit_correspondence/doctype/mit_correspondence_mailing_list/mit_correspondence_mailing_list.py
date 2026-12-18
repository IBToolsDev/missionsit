# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Mailing List: a named group of a missionary's supporters, such as "Christmas cards" or "Monthly letter".

Email Campaigns and Postal Mailings send to a list instead of to every supporter. Add supporters takes the
missionary's active supporters by how they like to hear from you. A list holds only its missionary's own
supporters (missionsit.missionary_scope).
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import check_contact_in_reach

LIST = "Mit Correspondence Mailing List"
SUPPORTER = "Mit Contacts Supporter"
PREFERENCES = ("Email", "Paper", "Both", "None")


class MitCorrespondenceMailingList(Document):
	"""A group of supporters to write to together."""

	def validate(self):
		seen, members = set(), []
		for row in self.members:
			if row.supporter in seen:
				continue
			check_contact_in_reach(self.missionary, row.supporter)
			seen.add(row.supporter)
			members.append(row)
		self.members = members
		for idx, row in enumerate(self.members, start=1):
			row.idx = idx
		self.member_count = len(self.members)

	def add_supporters(self, preferences: list[str] | None = None) -> int:
		"""Add the missionary's active supporters whose media preference is one of *preferences*, all when
		not given, and return how many were added."""
		filters = {"missionary": self.missionary, "status": "Active"}
		if preferences:
			filters["media_preference"] = ["in", preferences]
		have = {row.supporter for row in self.members}
		added = 0
		for name in frappe.get_all(SUPPORTER, filters=filters, pluck="name", order_by="full_name asc"):
			if name not in have:
				self.append("members", {"supporter": name})
				added += 1
		self.save()
		return added


def get_member_supporters(mailing_list: str) -> list[str]:
	"""The supporters on *mailing_list*, in list order."""
	return frappe.get_all(
		"Mit Correspondence Mailing List Member",
		filters={"parenttype": LIST, "parent": mailing_list},
		pluck="supporter",
		order_by="idx asc",
	)


@frappe.whitelist(methods=["POST"])
def add_supporters(name: str, preferences: str | list | None = None) -> int:
	"""Add the missionary's active supporters to the list *name*, by media *preferences*. Changes data."""
	doc = frappe.get_doc(LIST, name)
	doc.check_permission("write")
	if isinstance(preferences, str):
		preferences = frappe.parse_json(preferences) if preferences.startswith("[") else [preferences]
	preferences = [p for p in (preferences or []) if p in PREFERENCES]
	return doc.add_supporters(preferences)
