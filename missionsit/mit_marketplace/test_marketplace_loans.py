# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for loans and the Marketplace home: a loan's status and its dates, a loan for a request, who reads
a loan, the loans past their return date, and the menu's three groups."""

import json
import os

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_marketplace.page.marketplace import marketplace as home
from missionsit.mit_marketplace.test_marketplace_records import make_listing
from missionsit.test_tentmaker_scope import make_user

LOAN = "Mit Marketplace Loan"
REQUEST = "Mit Marketplace Request"
MENU = os.path.join(os.path.dirname(__file__), "sidebar", "mit_marketplace", "mit_marketplace.json")


def make_loan(missionary: str, item: str, **values):
	return make({"doctype": LOAN, "item_name": item, "kind": "Equipment", "missionary": missionary, **values})


class TestMarketplaceLoans(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_status_and_dates_follow_each_other(self):
		_, missionary = make_missionary("loan-dates")
		lent = make_loan(missionary, "Tent", status="Out")
		self.assertEqual(str(lent.out_on), today())
		lent.returned_on = today()
		lent.save()
		self.assertEqual(lent.status, "Returned")
		with self.assertRaises(frappe.ValidationError):
			make_loan(missionary, "Ladder", out_on=today(), due_on=add_days(today(), -1))

	def test_loan_for_a_request_is_for_the_missionary_who_asked(self):
		_, missionary = make_missionary("loan-asks")
		_, someone = make_missionary("loan-someone")
		listing = make_listing("Loan minivan")
		request = make(
			{"doctype": REQUEST, "missionary": missionary, "request_for": "Listing", "listing": listing}
		)
		loan = make_loan(missionary, "Minivan", request=request.name)
		self.assertEqual(loan.listing, listing)
		with self.assertRaises(frappe.ValidationError):
			make_loan(someone, "Minivan again", request=request.name)

	def test_loan_reaches_its_missionary_and_lender_only(self):
		lender = make_user("loan-lender@example.com", "Missions Church User")
		user, missionary = make_missionary("loan-reader")
		_, someone = make_missionary("loan-elsewhere")
		mine = make_loan(missionary, "Projector")
		mine.db_set("owner", lender)
		other = make_loan(someone, "Crib")
		for reader in (lender, user):
			with self.subTest(reader=reader):
				frappe.set_user(reader)
				names = frappe.get_list(LOAN, filters={"name": ["in", [mine.name, other.name]]}, pluck="name")
				self.assertEqual(names, [mine.name])
				self.assertFalse(frappe.has_permission(LOAN, "read", other.name))

	def test_home_shows_loans_out_and_flags_the_late_ones(self):
		_, missionary = make_missionary("loan-home")
		late = make_loan(
			missionary,
			"Late camping stove",
			status="Out",
			out_on=add_days(today(), -20),
			due_on=add_days(today(), -2),
		)
		make_loan(missionary, "Returned car seat", status="Returned", out_on=add_days(today(), -20))
		attention = {row["label"]: row for row in home.get_attention() if row}
		self.assertGreaterEqual(attention["Loans past their return date"]["count"], 1)
		box = next(s for s in home.get_home()["sections"] if s and s["key"] == "loans")
		rows = {row["name"]: row for row in box["rows"]}
		self.assertEqual(rows[late.name]["badge"], "Overdue")
		self.assertNotIn("Returned car seat", [row["title"] for row in box["rows"]])

	def test_home_lists_the_dated_loans_and_needs_before_the_undated(self):
		_, missionary = make_missionary("loan-undated")
		late = make_loan(missionary, "Dated loan", status="Out", out_on="2000-01-01", due_on="2000-01-02")
		soon = make(
			{
				"doctype": "Mit Marketplace Need",
				"need_title": "Dated need",
				"missionary": missionary,
				"from_date": "2000-01-01",
			}
		)
		for n in range(6):
			make_loan(missionary, f"Open loan {n}", status="Out")
			make(
				{"doctype": "Mit Marketplace Need", "need_title": f"Open need {n}", "missionary": missionary}
			)
		sections = {s["key"]: s for s in home.get_home()["sections"] if s}
		self.assertIn(late.name, [row["name"] for row in sections["loans"]["rows"]])
		self.assertIn(soon.name, [row["name"] for row in sections["needs"]["rows"]])

	def test_home_counts_places_only_for_an_event_with_a_limit(self):
		event = make(
			{
				"doctype": "Mit Marketplace Event",
				"event_name": "Open house",
				"status": "Open",
				"start_date": today(),
			}
		)
		sections = {s["key"]: s for s in home.get_home()["sections"] if s}
		row = next(row for row in sections["events"]["rows"] if row["name"] == event.name)
		self.assertNotIn("places", row["meta"])

	def test_menu_groups_the_lists_in_three(self):
		with open(MENU) as f:
			items = json.load(f)["items"]
		groups, current = {}, None
		for item in items:
			if item["type"] == "Section Break":
				current = groups.setdefault(item["label"], [])
			elif item["type"] == "Link" and current is not None:
				current.append(item)
		self.assertEqual(list(groups), ["Offered", "Asked", "People and Trust"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		self.assertIn("Loans", [link["label"] for link in groups["Offered"]])
		icons = [link["icon"] for links in groups.values() for link in links]
		self.assertEqual(len(icons), len(set(icons)))
