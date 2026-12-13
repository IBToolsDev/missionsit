# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""All Contacts: one row for a contact of any kind, kept in step with its own record
(missionsit.mit_contacts.all_contacts)."""

from frappe.model.document import Document

from missionsit.mit_contacts.all_contacts import create_contact


class MitContactsAll(Document):
	"""One row for a contact of any kind, kept in step with its own record."""

	def before_insert(self):
		if not self.flags.from_contact:
			create_contact(self)
