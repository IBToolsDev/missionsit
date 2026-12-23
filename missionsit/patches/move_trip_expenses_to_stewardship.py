# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Move each `Mit Trips Expense` into `Mit Stewardship Expense`, which already names a trip.

Trip expenses were kept twice: as Trip Expenses in Trips, and as Stewardship Expenses with a trip. The money is
now kept once, in Stewardship. Each Trip Expense becomes a Stewardship Expense for its trip and the trip's
missionary, with its receipt and attachments. The categories map to Stewardship's own, and the old category,
who paid and the participant are kept in the description.

This runs under `pre_model_sync`, while the Trip Expense table is still there. Each moved row is deleted, so the
patch is safe to run twice. Migrate then drops the DocType as an orphan, because its folder is gone.
"""

import frappe

OLD = "Mit Trips Expense"
NEW = "Mit Stewardship Expense"
CATEGORY = {"Travel": "Travel", "Lodging": "Housing", "Meals": "Ministry", "Supplies": "Ministry"}


def execute():
	if not frappe.db.table_exists(OLD) or not frappe.db.exists("DocType", NEW):
		return
	old, trip = frappe.qb.DocType(OLD), frappe.qb.DocType("Mit Trips")
	rows = (
		frappe.qb.from_(old)
		.left_join(trip)
		.on(trip.name == old.trip)
		.select(
			old.name,
			old.trip,
			old.expense_date,
			old.category,
			old.participant,
			old.amount,
			old.currency,
			old.paid_by,
			old.description,
			old.receipt,
			trip.missionary,
		)
	).run(as_dict=True)
	for row in rows:
		move(row)
	frappe.db.commit()


def move(row) -> None:
	"""Copy one Trip Expense into Stewardship, move its attachments, then delete it."""
	doc = frappe.get_doc(
		{
			"doctype": NEW,
			"missionary": row.missionary,
			"trip": row.trip,
			"expense_date": row.expense_date,
			"category": CATEGORY.get(row.category, "Other"),
			"status": "Recorded",
			"amount": row.amount,
			"currency": row.currency,
			"receipt": row.receipt,
			"description": describe(row),
		}
	)
	# Straight into the table: the hooks of an expense write to fields that this migrate has yet to add. Later
	# patches post its ledger line and work out what the trip spent. A trip with no missionary still keeps its
	# expense; the missionary can be filled in later.
	doc.db_insert()
	file = frappe.qb.DocType("File")
	frappe.qb.update(file).set(file.attached_to_doctype, NEW).set(file.attached_to_name, doc.name).where(
		(file.attached_to_doctype == OLD) & (file.attached_to_name == row.name)
	).run()
	frappe.db.delete(OLD, {"name": row.name})


def describe(row) -> str:
	"""The Trip Expense's description, with what Stewardship has no field for."""
	notes = [
		row.description,
		f"Trip expense category: {row.category}" if row.category else None,
		f"Paid by: {row.paid_by}" if row.paid_by else None,
		f"Participant: {row.participant}" if row.participant else None,
	]
	return "\n".join(note for note in notes if note)
