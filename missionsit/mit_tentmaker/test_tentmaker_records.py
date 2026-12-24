# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the tentmaker lists: a Tentmaker reaches only their own, a record links only to its own
tentmaker's work, the filled-in fields, and the report prints."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from missionsit.mit_configs.editor import renderer
from missionsit.test_tentmaker_scope import make, make_user

TENTMAKER = "Mit Directory Tentmakers"
JOB = "Mit Tentmaker Job"
INCOME = "Mit Tentmaker Income"


def make_tentmaker(key: str) -> tuple[str, str, str]:
	"""A Tentmaker's user, their record and one job of theirs."""
	user = make_user(f"tent-records-{key}@example.com", "Tentmaker")
	tentmaker = make({"doctype": TENTMAKER, "tentmaker_name": f"Records {key}", "user": user}).name
	job = make({"doctype": JOB, "job_title": f"Records job {key}", "tentmaker": tentmaker}).name
	return user, tentmaker, job


class TestTentmakerRecords(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_tentmaker_reaches_only_their_own_and_new_work_is_theirs(self):
		user, tentmaker, job = make_tentmaker("mine")
		_, other, _ = make_tentmaker("theirs")
		theirs = make({"doctype": INCOME, "tentmaker": other, "description": "Theirs", "amount": 5})
		frappe.set_user(user)
		mine = frappe.get_doc(
			{"doctype": INCOME, "description": "Mine", "amount": 10, "source_type": "Job", "job": job}
		).insert()
		self.assertEqual(mine.tentmaker, tentmaker)
		seen = frappe.get_list(INCOME, pluck="name")
		self.assertIn(mine.name, seen)
		self.assertNotIn(theirs.name, seen)
		self.assertFalse(frappe.has_permission(INCOME, "read", theirs.name))

	def test_record_links_only_to_its_own_tentmakers_work(self):
		_, tentmaker, _ = make_tentmaker("links")
		_, _, their_job = make_tentmaker("links-other")
		with self.assertRaises(frappe.PermissionError):
			make(
				{
					"doctype": "Mit Tentmaker Work Permit",
					"tentmaker": tentmaker,
					"permit_type": "Work Permit",
					"country": "Greece",
					"job": their_job,
				}
			)

	def test_a_job_cannot_end_before_it_starts(self):
		_, _, job = make_tentmaker("job-dates")
		doc = frappe.get_doc(JOB, job)
		doc.update({"start_date": today(), "end_date": add_days(today(), -1)})
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_renewal_date_follows_a_new_expiry(self):
		_, tentmaker, _ = make_tentmaker("renewal")
		permit = make(
			{
				"doctype": "Mit Tentmaker Work Permit",
				"tentmaker": tentmaker,
				"permit_type": "Work Permit",
				"country": "Greece",
				"expiry_date": add_days(today(), 5),
			}
		)

		def renew_by(**changes) -> int:
			"""Days from today to the renewal date after saving *changes* made in a new copy."""
			doc = frappe.get_doc(permit.doctype, permit.name)
			doc.update(changes)
			doc.save()
			return (getdate(doc.renew_by_date) - getdate(today())).days

		before = renew_by()
		self.assertEqual(renew_by(expiry_date=add_days(today(), 370)), before + 365)
		self.assertEqual(
			renew_by(expiry_date=add_days(today(), 500), renew_by_date=add_days(today(), 100)), 100
		)
		self.assertEqual(renew_by(notes="Unchanged dates"), 100)

		doc = frappe.get_doc(permit.doctype, permit.name)
		doc.expiry_date = None
		doc.save()
		self.assertIsNone(doc.renew_by_date)

	def test_filled_in_fields(self):
		_, tentmaker, job = make_tentmaker("fields")
		permit = make(
			{
				"doctype": "Mit Tentmaker Work Permit",
				"tentmaker": tentmaker,
				"permit_type": "Business Visa",
				"country": "Greece",
				"expiry_date": add_days(today(), 100),
			}
		)
		self.assertEqual(getdate(permit.renew_by_date), getdate(add_days(today(), 40)))
		income = make(
			{
				"doctype": INCOME,
				"tentmaker": tentmaker,
				"description": "Salary",
				"amount": 100,
				"source_type": "Company",
				"job": job,
			}
		)
		self.assertIsNone(income.job)
		tax = make(
			{
				"doctype": "Mit Tentmaker Tax Filing",
				"tentmaker": tentmaker,
				"country": "Greece",
				"tax_year": "2026",
				"status": "Filed",
			}
		)
		self.assertEqual((tax.filing_name, str(tax.filed_on)), ("Greece 2026", today()))
		with self.assertRaises(frappe.ValidationError):
			make(
				{
					"doctype": "Mit Tentmaker Contract",
					"tentmaker": tentmaker,
					"client_name": "Backwards",
					"start_date": today(),
					"end_date": add_days(today(), -1),
				}
			)

	def test_report_is_written_in_the_editor_and_prints(self):
		self.assertEqual(renderer.get_registry()["Mit Tentmaker Report"]["outputs"], ["pdf", "print"])
		_, tentmaker, _ = make_tentmaker("report")
		report = make(
			{
				"doctype": "Mit Tentmaker Report",
				"tentmaker": tentmaker,
				"report_name": "Autumn",
				"blocks": [{"block_type": "Heading", "heading": "The shop and the church"}],
			}
		)
		self.assertIn("The shop and the church", renderer.render(report, "print"))

	def test_resume_prints_without_the_mission(self):
		self.assertEqual(renderer.get_registry()["Mit Tentmaker Resume"]["parts"], [])
		frappe.db.set_single_value("Mit Configs Settings", "display_name", "Antioch Mission Board")
		_, tentmaker, _ = make_tentmaker("resume")
		resume = make(
			{
				"doctype": "Mit Tentmaker Resume",
				"tentmaker": tentmaker,
				"resume_name": "Teaching jobs",
				"blocks": [{"block_type": "Heading", "heading": "Priscilla, weaving teacher"}],
			}
		)
		page = renderer.render(resume, "print").split("<body", 1)[1]
		self.assertIn("Priscilla, weaving teacher", page)
		self.assertNotIn("Antioch Mission Board", page)
		self.assertNotIn("Teaching jobs", page)
