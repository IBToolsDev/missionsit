# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Online Gift: one visit of a giver to Stripe's payment page, from the gift page until the gift is recorded.

Only missionsit.mit_stewardship.online_giving writes it. Nobody changes it by hand. Its name is random, because
the next number of a series stays locked until Stripe has answered, and every other giver would wait for it.
"""

from frappe.model.document import Document


class MitStewardshipCheckout(Document):
	"""One visit of a giver to Stripe's payment page."""
