# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Health profile records in the Missionary module. They are private: a Missionary reads and changes the
profiles about themselves and their household, whoever wrote them, the Member Care role reads them all, and
an Organization Admin reads none."""

import frappe
from frappe import _
from frappe.model.document import Document

HOUSEHOLD = "Mit Missionary Household"


class MitMissionaryHealthProfile(Document):
	"""Health Profile: what a doctor needs to know in an emergency about a missionary or a member of their
	household."""

	def validate(self):
		if self.household_member:
			member = frappe.db.get_value(
				HOUSEHOLD, self.household_member, ["missionary", "member_name"], as_dict=True
			)
			if not member or member.missionary != self.missionary:
				frappe.throw(_("{0} is not in this missionary's household.").format(self.household_member))
			self.person_name = member.member_name
		else:
			self.person_name = frappe.db.get_value(
				"Mit Directory Missionaries", self.missionary, "missionary_name"
			)
		same = {
			"name": ["!=", self.name],
			"missionary": self.missionary,
			"household_member": self.household_member or ["is", "not set"],
		}
		if frappe.db.exists(self.doctype, same):
			frappe.throw(_("{0} already has a health profile.").format(self.person_name))
