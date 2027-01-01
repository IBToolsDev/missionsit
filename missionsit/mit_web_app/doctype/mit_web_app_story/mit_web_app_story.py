# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Story: a story from the field to share on the web app.

A story is published only when the people in it agreed to it being shared. It may link to the project,
decision or baptism it tells of, which must be the same missionary's.
"""

import frappe
from frappe import _

from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitWebAppStory(OutreachRecord):
	"""A story from the field."""

	linked = ("project", "decision", "baptism")

	def validate(self):
		super().validate()
		if self.is_published and not self.has_consent:
			frappe.throw(_("Tick Agreed to Share before publishing this story."))
