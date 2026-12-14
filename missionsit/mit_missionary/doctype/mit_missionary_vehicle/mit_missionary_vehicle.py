# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Vehicle records in the Missionary module."""

from frappe.model.document import Document
from frappe.utils import getdate

# The papers that expire, each warned about on the Missionary home through Next Expiry.
EXPIRY_FIELDS = ("registration_expiry_date", "insurance_expiry_date", "inspection_due_date")


class MitMissionaryVehicle(Document):
	"""Vehicle: a vehicle a missionary drives on the field, with the dates its papers expire."""

	def validate(self):
		dates = [getdate(self.get(field)) for field in EXPIRY_FIELDS if self.get(field)]
		self.next_expiry_date = min(dates) if dates else None
