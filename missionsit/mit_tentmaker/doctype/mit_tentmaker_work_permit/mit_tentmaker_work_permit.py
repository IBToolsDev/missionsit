# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Work Permit: a visa or permit that lets a tentmaker live and work in a country.

The job or company that sponsors it is kept with it, and its renewal date is filled in from the expiry.
"""

from frappe.utils import add_days

from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord

SETTINGS = ModuleSettings("Mit Configs Tentmaker Settings")


class MitTentmakerWorkPermit(TentmakerRecord):
	"""A visa or permit to live and work in a country."""

	linked = ("job", "company")
	date_range = ("issued_on", "expiry_date")

	def validate(self):
		super().validate()
		if self.is_expiry_moved():
			self.renew_by_date = None
		if self.expiry_date and not self.renew_by_date:
			self.renew_by_date = add_days(self.expiry_date, -SETTINGS.renew_days)

	def is_expiry_moved(self) -> bool:
		"""Whether a saved permit got a new expiry date, or lost it, while its renewal date stayed."""
		return (
			not self.is_new()
			and self.has_value_changed("expiry_date")
			and not self.has_value_changed("renew_by_date")
		)
