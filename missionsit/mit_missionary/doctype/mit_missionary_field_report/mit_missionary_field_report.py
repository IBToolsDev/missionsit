# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Field Report records in the Missionary module."""

from frappe.model.document import Document

from missionsit.mit_missionary.ministry_goals import refresh_goals


class MitMissionaryFieldReport(Document):
	"""Field Report: a missionary's ministry figures and news for one period, for the sending church or agency."""

	def on_update(self):
		refresh_goals(self)

	def on_trash(self):
		refresh_goals(self, is_leaving=True)
