# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give the General Ledger lines that gifts, expenses, transfers and claims posted their financial period.

A posted line had none. It now gets the shortest period that covers its date, as a new one does. Lines added
by hand stay as they are.
"""

import frappe

from missionsit.mit_stewardship import ledger


def execute():
	periods = frappe.get_all(ledger.PERIOD, fields=["start_date", "end_date"])
	if periods:
		ledger.set_periods(min(p.start_date for p in periods), max(p.end_date for p in periods))
