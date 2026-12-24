# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the patches that bring an older site up to date: moved trip expenses and logs can be used at
once, migrate finds the app's new modules, and totals, ledger lines and thank-yous left behind by a corrected
gift are put right."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from missionsit.api.test_web import use_country
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_stewardship.test_stewardship_records import make_account, make_supporter
from missionsit.patches import (
	clear_deleted_contacts,
	fill_deputation_log_series,
	gift_records_follow_missionary,
	look_up_countries_given,
	mark_emailed_letters_sent,
	merge_deputation_logs,
	move_trip_expenses_to_stewardship,
	rename_campaign_update_text,
	separate_listing_review_notes,
	work_out_totals_again,
)
from missionsit.test_module_homes import use_currency

DONATION = "Mit Stewardship Donation"
EXPENSE = "Mit Stewardship Expense"
LEDGER = "Mit Stewardship General Ledger"
THANKS = "Mit Correspondence Gift Thank You"
LOG = "Mit Deputation Log"
LISTING = "Mit Marketplace Listing"
CHURCH = "Mit Directory Church"
SUBMISSION = "Mit Directory Church Submission"


class TestUpgradePatches(IntegrationTestCase):
	def setUp(self):
		use_currency(self, "USD")
		_, self.missionary = make_missionary("upgrade")

	def tearDown(self):
		frappe.db.rollback()

	def make_trip(self) -> str:
		return make({"doctype": "Mit Trips", "trip_name": "Upgrade Trip", "missionary": self.missionary}).name

	def test_a_letter_that_a_campaign_or_a_mailing_sent_becomes_sent(self):
		letters = [
			make(
				{
					"doctype": "Mit Correspondence Prayer Letter",
					"title": f"Upgrade Letter {status}",
					"missionary": self.missionary,
				}
			).name
			for status in ("Sent", "Draft", "Sent by Hand", "Posted")
		]
		campaigns = (("Sent", "2026-12-09 08:00:00"), ("Draft", None), ("Sent", None))
		for name, (status, sent_date) in zip(letters, campaigns, strict=False):
			make(
				{
					"doctype": "Mit Correspondence Email Campaign",
					"title": "Upgrade Campaign",
					"missionary": self.missionary,
					"prayer_letter": name,
					"status": status,
					"sent_date": sent_date,
				}
			)
		make(
			{
				"doctype": "Mit Correspondence Postal Mailing",
				"mailing_title": "Upgrade Mailing",
				"missionary": self.missionary,
				"piece": "Prayer Letter",
				"prayer_letter": letters[3],
				"mailing_date": "2026-12-10",
				"status": "Sent",
			}
		)
		mark_emailed_letters_sent.execute()
		found = [
			frappe.db.get_value("Mit Correspondence Prayer Letter", name, ["status", "letter_date"])
			for name in letters
		]
		self.assertEqual(
			[(status, str(date)) for status, date in found],
			[("Sent", "2026-12-09"), ("Draft", "None"), ("Draft", "None"), ("Sent", "2026-12-10")],
		)

	def test_a_deleted_contact_leaves_its_household_and_gift(self):
		everyone = "Mit Contacts All"
		friends = [
			make({"doctype": "Mit Contacts Friends", "contact_name": name, "missionary": self.missionary})
			for name in ("Upgrade Gone", "Upgrade Here")
		]
		gone, here = (frappe.db.get_value(everyone, {"contact": friend.name}) for friend in friends)
		household = make(
			{
				"doctype": "Mit Contacts Household",
				"household_name": "Upgrade Household",
				"missionary": self.missionary,
				"members": [{"member": gone}, {"member": here}],
			}
		)
		gift = make(
			{
				"doctype": "Mit Contacts Gift in Kind",
				"gift": "Bread",
				"missionary": self.missionary,
				"giver": gone,
			}
		)
		frappe.db.delete(everyone, {"name": gone})  # as deleting the contact left it
		frappe.db.set_value(everyone, here, "contact_name", "Upgrade Renamed")
		clear_deleted_contacts.execute()
		for doc in (household, gift):
			doc.reload()
			doc.save()
		self.assertEqual([row.member_name for row in household.members], ["Upgrade Renamed"])
		self.assertEqual((gift.giver, gift.giver_name), (None, "Upgrade Gone"))

	def make_gift(self, **values):
		return make(
			{
				"doctype": DONATION,
				"supporter": make_supporter(self.missionary, "Upgrade Giver"),
				"missionary": self.missionary,
				"amount": 100,
				"currency": "USD",
				"donation_date": today(),
				**values,
			}
		)

	def test_migrate_finds_a_module_that_its_cache_does_not_have(self):
		self.addCleanup(frappe.setup_module_map)
		self.addCleanup(frappe.clear_cache)
		frappe.local.module_app = {"core": "frappe"}  # as read from an old cache
		frappe.clear_cache()
		for method in frappe.get_hooks("before_migrate", app_name="missionsit"):
			frappe.get_attr(method)()
		missing = {frappe.scrub(name) for name in frappe.get_module_list("missionsit")} - set(
			frappe.local.module_app
		)
		self.assertFalse(missing)

	def test_a_trip_expense_moves_before_the_new_fields_exist(self):
		trip = self.make_trip()
		row = frappe._dict(
			name="TEXP-UPGRADE", trip=trip, missionary=self.missionary, expense_date=today(), amount=45
		)
		with patch.object(frappe.db, "delete"):  # the old table is gone from this site
			move_trip_expenses_to_stewardship.move(row)
		moved = frappe.get_all(EXPENSE, filters={"trip": trip}, fields=["name", "amount", "naming_series"])
		self.assertEqual([(line.amount, bool(line.naming_series)) for line in moved], [(45, True)])
		# The hooks of an expense write to fields that the migrate has not made yet.
		self.assertFalse(frappe.db.exists(LEDGER, {"source_name": moved[0].name}))
		work_out_totals_again.execute()
		self.assertEqual(frappe.db.get_value("Mit Trips", trip, "spent"), 45)

	def test_a_moved_log_can_be_saved(self):
		row = frappe._dict(
			name="CLOG-UPGRADE",
			owner="Administrator",
			missionary=self.missionary,
			church=make({"doctype": "Mit Directory Church", "church_name": "Upgrade Church"}).name,
			summary="Called the pastor",
			direction="Outgoing",
			contact_date=today(),
		)
		with patch.object(frappe.db, "delete"):
			merge_deputation_logs.move(
				merge_deputation_logs.CONTACT,
				row,
				"Contact",
				merge_deputation_logs.CONTACT_FIELDS,
				"contact_date",
			)
		frappe.get_doc(LOG, row.name).save()
		frappe.db.set_value(LOG, row.name, "naming_series", None)
		self.assertRaises(frappe.MandatoryError, frappe.get_doc(LOG, row.name).save)
		fill_deputation_log_series.execute()
		frappe.get_doc(LOG, row.name).save()

	def test_records_of_a_moved_gift_follow_it(self):
		_, other = make_missionary("upgrade-other")
		gift = self.make_gift()
		frappe.db.set_value(DONATION, gift.name, "missionary", other)
		gift_records_follow_missionary.execute()
		self.assertEqual(frappe.db.get_value(LEDGER, {"source_name": gift.name}, "missionary"), other)
		self.assertEqual(frappe.db.get_value(THANKS, {"donation": gift.name}, "missionary"), other)

	def test_review_notes_of_a_listing_from_the_web_leave_its_notes(self):
		listings = {
			from_web: make(
				{
					"doctype": LISTING,
					"listing_title": f"Upgrade Listing {from_web}",
					"listing_type": "Housing",
					"notes": "Email given: someone@",
					"from_web": from_web,
				}
			).name
			for from_web in (1, 0)
		}
		sent = frappe.get_doc(LISTING, listings[1])
		sent.update({"notes": "Email given: someone@example", "city": "Leeds"}).save(ignore_version=False)
		permission = {"parent": LISTING, "parenttype": "DocType", "parentfield": "permissions"}
		make({"doctype": "Custom DocPerm", **permission, "role": "Organization Admin", "permlevel": 0})
		self.addCleanup(frappe.clear_cache, doctype=LISTING)
		for _run in range(2):
			separate_listing_review_notes.execute()
		self.assertEqual(
			frappe.db.get_value(LISTING, listings[1], ["notes", "review_notes"]),
			(None, "Email given: someone@example"),
		)
		history = frappe.db.get_value("Version", {"ref_doctype": LISTING, "docname": listings[1]}, "data")
		self.assertIn("Leeds", history)
		self.assertNotIn("Email given", history)
		self.assertEqual(frappe.db.get_value(LISTING, listings[0], "notes"), "Email given: someone@")
		self.assertEqual(
			set(frappe.get_all("Custom DocPerm", {"parent": LISTING, "permlevel": 1}, pluck="role")),
			{"System Manager", "Organization Admin"},
		)

	def test_a_country_that_a_visitor_gave_is_looked_up_again(self):
		use_country(self, "United States")

		def add(given: str, country: str = "United States") -> tuple[str, str]:
			church = make({"doctype": CHURCH, "church_name": given, "country": country}).name
			submission = make(
				{
					"doctype": SUBMISSION,
					"church_name": given,
					"country": country,
					"church": church,
					"review_notes": f"Email given: x\n{given}",
				}
			).name
			return church, submission

		laos = add("Country given: Laos")
		england = add("País indicado: Inglaterra")
		unknown = add("Country given: Atlantis")
		set_by_hand = add("Country given: Laos", "Thailand")
		look_up_countries_given.execute()

		def countries(names: tuple[str, str]) -> tuple:
			church, submission = names
			return (
				*frappe.db.get_value(CHURCH, church, ["country", "visibility"]),
				frappe.db.get_value(SUBMISSION, submission, "country"),
			)

		self.assertEqual(
			countries(laos),
			("Lao Peoples Democratic Republic", "Private", "Lao Peoples Democratic Republic"),
		)
		self.assertEqual(countries(england), ("United Kingdom", "Public", "United Kingdom"))
		self.assertEqual(countries(unknown), ("United States", "Public", ""))
		self.assertEqual(countries(set_by_hand), ("Thailand", "Public", "Thailand"))

	def test_a_church_under_the_sites_own_country_record_turns_private(self):
		churches = []
		for name in ("North Korea", "Tierra Uno"):
			country = frappe.get_doc({"doctype": "Country", "country_name": name, "code": "kp"})
			country.insert(ignore_if_duplicate=True)
			churches.append(make({"doctype": CHURCH, "church_name": name, "country": "Japan"}).name)
			frappe.db.set_value(CHURCH, churches[-1], "country", name)
		look_up_countries_given.execute()
		for church in churches:
			self.assertEqual(frappe.db.get_value(CHURCH, church, "visibility"), "Private")

	def test_the_text_of_a_campaign_update_moves_to_its_new_field(self):
		update = "Mit Web App Campaign Update"
		frappe.db.rollback()  # A changed table commits what is open.
		if not frappe.db.has_column(update, "update"):
			frappe.db.sql_ddl(f"alter table `tab{update}` add column `update` longtext")
			frappe.client_cache.delete_value(f"table_columns::tab{update}")
			# The patch runs for real below, so the updates that the site has keep their texts.
			frappe.db.sql(f"update `tab{update}` set `update` = update_text")
			frappe.db.commit()
		_, missionary = make_missionary("upgrade")
		campaign = {"doctype": "Mit Web App Campaign", "campaign_name": "Upgrade News"}
		campaign = make({**campaign, "missionary": missionary}).name
		name = make({"doctype": update, "campaign": campaign, "update_title": "News"}).name
		frappe.db.sql(f"update `tab{update}` set `update` = '<p>Old</p>' where name = %s", name)
		with patch.object(frappe.db, "sql_ddl") as sql_ddl:
			rename_campaign_update_text.execute()
		self.assertIn("drop column `update`", sql_ddl.call_args.args[0])
		self.assertEqual(frappe.db.get_value(update, name, "update_text"), "<p>Old</p>")
		frappe.db.rollback()
		for _run in range(2):
			rename_campaign_update_text.execute()
			self.assertFalse(frappe.db.has_column(update, "update"))

	def test_old_totals_are_worked_out_again(self):
		account = make_account(self.missionary, "Upgrade Bank", 500)
		campaign = make({"doctype": "Mit Web App Campaign", "campaign_name": "Upgrade Campaign"}).name
		goer = make({"doctype": "Mit Trips Participant", "trip": self.make_trip(), "full_name": "Goer"}).name
		gift = self.make_gift(campaign=campaign, trip_participant=goer, deposited_to=account)
		totals = (
			("Mit Stewardship Account", account, "current_balance"),
			("Mit Web App Campaign", campaign, "amount_raised"),
			("Mit Trips Participant", goer, "amount_raised"),
			(THANKS, frappe.db.get_value(THANKS, {"donation": gift.name}), "amount"),
		)
		right = [frappe.db.get_value(*total) for total in totals]
		self.assertEqual(right, [600, 100, 100, 100])
		modified = frappe.db.get_value(*totals[1][:2], "modified")
		for total in totals:
			frappe.db.set_value(*total, 7, update_modified=False)
		work_out_totals_again.execute()
		self.assertEqual([frappe.db.get_value(*total) for total in totals], right)
		self.assertEqual(frappe.db.get_value(*totals[1][:2], "modified"), modified)

	def test_a_waiting_thank_you_takes_the_currency_and_missionary_of_its_gift(self):
		gift = self.make_gift()
		thanks = frappe.db.get_value(THANKS, {"donation": gift.name})
		frappe.db.set_value(THANKS, thanks, {"currency": "EUR", "missionary": None})
		work_out_totals_again.execute()
		self.assertEqual(
			frappe.db.get_value(THANKS, thanks, ["currency", "missionary"]), ("USD", self.missionary)
		)
