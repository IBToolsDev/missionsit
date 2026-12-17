# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Newsletter: numbered issues of a missionary's news and stories, written in the Editor, sent to supporters by an
Email Campaign and published on the web at /newsletter/<web id>."""

import frappe
from frappe.model.document import Document

from missionsit.mit_correspondence.doctype.mit_correspondence_editor import renderer


class MitCorrespondenceNewsletter(Document):
	"""A numbered issue of a missionary's newsletter."""

	def before_insert(self):
		if not self.issue_number and self.missionary:
			self.issue_number = get_next_issue_number(self.missionary)

	def validate(self):
		if self.publish_on_web and not self.web_id:
			self.web_id = renderer.new_web_id()


def get_next_issue_number(missionary: str) -> int:
	"""The number after *missionary*'s highest newsletter issue, or 1."""
	highest = frappe.get_all(
		"Mit Correspondence Newsletter",
		filters={"missionary": missionary},
		pluck="issue_number",
		order_by="issue_number desc",
		limit=1,
	)
	return int(highest[0] or 0) + 1 if highest else 1
