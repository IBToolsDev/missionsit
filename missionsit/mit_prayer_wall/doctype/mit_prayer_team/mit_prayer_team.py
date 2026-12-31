# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Team: the supporters and users who pray for a missionary and receive their requests, alerts
and calendars."""

from frappe.model.document import Document

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.shared_names import check_name_once


class MitPrayerTeam(Document):
	"""The people who pray for one missionary."""

	def validate(self):
		check_name_once(self)
		before = self.get_doc_before_save()
		saved = {(row.supporter, row.user) for row in before.members} if before else set()
		for row in self.members:
			if (row.supporter, row.user) not in saved:
				check_contact_in_reach(self.missionary, row.supporter, row.user)
