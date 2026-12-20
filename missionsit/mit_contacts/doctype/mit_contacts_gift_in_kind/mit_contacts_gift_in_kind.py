# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Gift in Kind: a gift to a missionary that is not money, and whether it has been thanked."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import today


class MitContactsGiftinKind(Document):
	"""A gift that is not money, such as a care package, equipment or the use of a house."""

	def validate(self):
		if (
			self.giver
			and frappe.db.get_value("Mit Contacts All", self.giver, "missionary") != self.missionary
		):
			frappe.throw(_("{0} is not a contact of this missionary.").format(self.giver))
		if self.is_thanked and not self.thanked_on:
			self.thanked_on = today()
		if not self.is_thanked:
			self.thanked_on = None
