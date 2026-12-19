# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Baptism: a believer baptized, with the church and the decision that came before it.

The person is filled in from the decision, when one is chosen.
"""

import frappe

from missionsit.mit_outreach.outreach_record import OutreachRecord

DECISION = "Mit Outreach Decision"


class MitOutreachBaptism(OutreachRecord):
	"""A believer baptized."""

	linked = ("decision", "group")

	def before_validate(self):
		super().before_validate()
		if self.decision and not self.person_name:
			self.person_name = frappe.db.get_value(DECISION, self.decision, "person_name")
