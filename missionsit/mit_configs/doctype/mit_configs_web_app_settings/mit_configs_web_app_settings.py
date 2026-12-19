# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Web App Settings: what visitors can do on the web app at /missions, and how its forms answer.

The switches decide which forms the web app shows. The Web App home can flip them too.
"""

from frappe.model.document import Document


class MitConfigsWebAppSettings(Document):
	"""What visitors can do on the web app."""
