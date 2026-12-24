# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Interaction: a logged touchpoint between a missionary and a supporter."""

import frappe
from frappe.model.document import Document

from missionsit.missionary_scope import check_contact_in_reach


class MitCorrespondenceInteraction(Document):
	"""A logged touchpoint between a missionary and a supporter."""

	def validate(self):
		self._sync_missionary_from_supporter()
		if self.has_value_changed("supporter") and not self.flags.ignore_permissions:
			check_contact_in_reach(self.missionary, self.supporter)

	def _sync_missionary_from_supporter(self):
		"""Set missionary from the supporter record when not already set."""
		if not self.missionary and self.supporter:
			self.missionary = frappe.db.get_value("Mit Contacts Supporter", self.supporter, "missionary")
