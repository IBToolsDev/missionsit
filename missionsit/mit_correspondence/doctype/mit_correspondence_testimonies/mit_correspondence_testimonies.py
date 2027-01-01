# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Testimonies: testimonies, answered prayers, stories and quotes from the field, kept to use in letters,
newsletters and talks.

Who May Read It says where a testimony may go. A Public testimony needs the agreement of the people in it,
and one marked Not to Share cannot be marked used. Each keeps where it was used, so the same one is not told
twice to the same people. It belongs to its missionary (missionsit.missionary_scope), and is not the Web
App's Story, which is for the public site.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class MitCorrespondenceTestimonies(Document):
	"""One testimony from the field."""

	def validate(self):
		if self.can_share == "Public" and not self.has_consent:
			frappe.throw(_("Tick The People in It Agreed before you make the testimony public."))
		if self.can_share == "Not to Share" and self.uses:
			frappe.throw(_("This testimony is marked Not to Share, so it cannot be marked used."))
		self.last_used_on = max((row.used_on for row in self.uses if row.used_on), default=None)
