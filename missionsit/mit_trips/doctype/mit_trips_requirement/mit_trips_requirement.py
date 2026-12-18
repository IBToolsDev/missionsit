# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip Requirement: something every participant on a trip must have or do, such as a passport, a visa or a
signed waiver. A trip lists the requirements it asks for, and each participant ticks them off."""

from frappe.model.document import Document


class MitTripsRequirement(Document):
	"""Something a trip's participants must have or do before they go."""

	pass
