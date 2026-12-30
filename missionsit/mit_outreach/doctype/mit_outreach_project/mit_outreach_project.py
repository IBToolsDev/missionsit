# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Project: a church plant, Bible institute, camp or other work a missionary leads.

Activities, partners, milestones, campaigns, groups and the other outreach lists name the project they
belong to.
"""

from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import check_church_in_reach
from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitOutreachProject(OutreachRecord):
	"""A work a missionary leads."""

	date_range = ("start_date", "target_date")

	def validate(self):
		super().validate()
		# A missionary reads the church they plant in full (own_church_names).
		if self.project_type == "Church Plant" and (
			self.has_value_changed("church") or self.has_value_changed("project_type")
		):
			check_church_in_reach(self, "church")
