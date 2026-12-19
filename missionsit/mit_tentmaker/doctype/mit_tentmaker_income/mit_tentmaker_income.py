# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Income: money a tentmaker earns from a job, a contract or their company.

Only the source chosen is kept: a job, a contract or a company.
"""

from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord

SOURCES = ("job", "contract", "company")


class MitTentmakerIncome(TentmakerRecord):
	"""Money earned from the work."""

	linked = ("job", "contract", "company")

	def validate(self):
		for source in SOURCES:
			if source.capitalize() != self.source_type:
				self.set(source, None)
		super().validate()
