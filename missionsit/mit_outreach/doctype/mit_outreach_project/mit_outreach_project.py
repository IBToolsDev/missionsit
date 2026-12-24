# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Project: a church plant, Bible institute, camp or other work a missionary leads.

Activities, partners, milestones, campaigns, groups and the other outreach lists name the project they
belong to.
"""

import frappe
from frappe import _

from missionsit.mit_outreach.outreach_record import OutreachRecord

CHURCH = "Mit Directory Church"


class MitOutreachProject(OutreachRecord):
	"""A work a missionary leads."""

	date_range = ("start_date", "target_date")

	def validate(self):
		super().validate()
		self._check_planted_church()

	def _check_planted_church(self):
		"""A church plant opens the full profile of its church to its missionary (own_church_names), so a
		missionary names a church that they may open already."""
		if self.project_type != "Church Plant" or not self.church or self.flags.ignore_permissions:
			return
		if not (self.has_value_changed("church") or self.has_value_changed("project_type")):
			return
		if not frappe.has_permission(CHURCH, "read", self.church):
			frappe.throw(
				_(
					"You cannot open the church {0} yet. Ask an administrator to set it on this project."
				).format(self.church),
				frappe.PermissionError,
			)
