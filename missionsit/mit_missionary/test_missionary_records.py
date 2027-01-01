# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for vaccinations, health profiles, member care check-ins and household bills: a later shot clears
the booster, only a missionary's latest check-in counts, check-ins and health profiles stay private, paying
a bill moves it on, the Missionary home shows the family and the next check-in, and the menu has three
groups of five lists."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, getdate, today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_missionary.page.missionary import missionary as home
from missionsit.module_home import month_keys
from missionsit.patches import count_report_periods_once
from missionsit.test_tentmaker_scope import serve

VACCINATION = "Mit Missionary Vaccination"
CHECK_IN = "Mit Missionary Member Care Check-in"
BILL = "Mit Missionary Household Bill"
HEALTH = "Mit Missionary Health Profile"


def make_user(key: str, role: str) -> str:
	return make(
		{
			"doctype": "User",
			"email": f"missionary-records-{key}@example.com",
			"first_name": f"Records {key}",
			"send_welcome_email": 0,
			"roles": [{"role": role}],
		}
	).name


def check_in(missionary: str, days_ago: int, **fields):
	return make(
		{
			"doctype": CHECK_IN,
			"missionary": missionary,
			"check_in_date": add_days(today(), -days_ago),
			**fields,
		}
	)


class TestMissionaryRecords(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_later_shot_clears_the_earlier_booster(self):
		_, missionary = make_missionary("records-booster")
		shot = {"doctype": VACCINATION, "missionary": missionary, "vaccine": "Typhoid"}
		first = make(
			{**shot, "given_on": add_days(today(), -1000), "booster_due_date": add_days(today(), 10)}
		)
		other = make({**shot, "vaccine": "Rabies", "given_on": add_days(today(), -900)})
		make({**shot, "given_on": today(), "booster_due_date": add_days(today(), 1000)})
		self.assertEqual(frappe.db.get_value(VACCINATION, first.name, "is_booster_done"), 1)
		self.assertEqual(frappe.db.get_value(VACCINATION, other.name, "is_booster_done"), 0)

	def test_vaccination_refuses_a_booster_before_the_shot_and_another_household(self):
		_, missionary = make_missionary("records-shot")
		_, other = make_missionary("records-shot-other")
		member = make(
			{"doctype": "Mit Missionary Household", "missionary": other, "member_name": "Not Theirs"}
		)
		shot = {"doctype": VACCINATION, "missionary": missionary, "vaccine": "Polio", "given_on": today()}
		with self.assertRaises(frappe.ValidationError):
			make({**shot, "booster_due_date": add_days(today(), -1)})
		with self.assertRaises(frappe.ValidationError):
			make({**shot, "household_member": member.name})

	def test_only_the_latest_check_in_counts(self):
		_, missionary = make_missionary("records-latest")
		old = check_in(missionary, 60, spiritual="In Crisis")
		new = check_in(missionary, 10, ministry_load="Manageable")
		self.assertEqual(frappe.db.get_value(CHECK_IN, old.name, "has_later_check_in"), 1)
		self.assertEqual(frappe.db.get_value(CHECK_IN, new.name, "has_later_check_in"), 0)
		self.assertEqual(old.is_in_crisis, 1)
		self.assertEqual(new.is_in_crisis, 0)
		new.delete()
		self.assertEqual(frappe.db.get_value(CHECK_IN, old.name, "has_later_check_in"), 0)

	def test_check_ins_stay_private(self):
		user, missionary = make_missionary("records-private")
		other_user, _ = make_missionary("records-private-other")
		care = make_user("care", "Member Care")
		admin = make_user("org-admin", "Organization Admin")
		serve(care, missionary)
		by_care = check_in(missionary, 30)
		frappe.set_user(user)
		own = frappe.get_doc({"doctype": CHECK_IN, "check_in_date": today()}).insert()
		self.assertEqual(own.missionary, missionary)
		self.assertEqual(frappe.get_list(CHECK_IN, pluck="name"), [own.name])

		frappe.set_user(other_user)
		self.assertEqual(frappe.get_list(CHECK_IN, pluck="name"), [])
		frappe.set_user(care)
		self.assertTrue({own.name, by_care.name} <= set(frappe.get_list(CHECK_IN, pluck="name")))
		frappe.set_user(admin)
		self.assertFalse(frappe.has_permission(CHECK_IN, "read"))

	def test_paying_a_bill_moves_it_on(self):
		user, missionary = make_missionary("records-bill")
		due = add_days(today(), 3)
		bill = {"doctype": BILL, "missionary": missionary, "bill_type": "Rent", "next_due_date": due}
		monthly = make({**bill, "bill_name": "Rent", "frequency": "Quarterly"})
		once = make({**bill, "bill_name": "Deposit", "frequency": "One Time"})
		frappe.set_user(user)
		home.mark_bill_paid(monthly.name)
		home.mark_bill_paid(once.name)
		monthly.reload()
		once.reload()
		self.assertEqual(getdate(monthly.next_due_date), getdate(add_months(due, 3)))
		self.assertEqual(getdate(monthly.last_paid_on), getdate(today()))
		self.assertEqual(once.status, "Stopped")

	def test_paid_bill_keeps_its_day_after_a_short_month(self):
		_, missionary = make_missionary("records-bill-day")
		bill = make(
			{
				"doctype": BILL,
				"missionary": missionary,
				"bill_name": "Rent",
				"bill_type": "Rent",
				"frequency": "Monthly",
				"next_due_date": "2027-01-31",
			}
		)
		paid = []
		for _payment in range(3):
			bill = frappe.get_doc(BILL, bill.name)
			bill.mark_paid()
			paid.append(str(bill.next_due_date))
		self.assertEqual(paid, ["2027-02-28", "2027-03-31", "2027-04-30"])

		bill = frappe.get_doc(BILL, bill.name)
		bill.next_due_date = "2027-05-15"
		bill.save()
		bill.mark_paid()
		self.assertEqual(str(bill.next_due_date), "2027-06-15")

		# A bill saved before the day was kept has none, and takes it from its date.
		bill.db_set({"due_day": 0, "next_due_date": "2027-07-29"})
		bill = frappe.get_doc(BILL, bill.name)
		bill.mark_paid()
		self.assertEqual((str(bill.next_due_date), bill.due_day), ("2027-08-29", 29))

	def test_the_same_time_is_reported_once(self):
		user, missionary = make_missionary("records-periods")
		year = getdate(today()).year
		goal = {"doctype": "Mit Missionary Ministry Goal", "missionary": missionary, "measure": "Baptisms"}
		this_year = make({**goal, "goal_name": "This year", "year": year, "target": 20}).name
		next_year = make({**goal, "goal_name": "Next year", "year": year + 1, "target": 20}).name

		def report(period: str, date: str, figure: int):
			return make(
				{
					"doctype": "Mit Missionary Field Report",
					"missionary": missionary,
					"title": f"{period} {date}",
					"period": period,
					"report_date": date,
					"baptisms": figure,
					"salvations": figure,
				}
			)

		def achieved(name: str) -> int:
			return frappe.db.get_value("Mit Missionary Ministry Goal", name, "achieved")

		annual = report("Annual", f"{year}-12-20", 100)
		self.assertEqual(achieved(this_year), 100)
		report("Quarterly", f"{year}-03-31", 50)
		self.assertEqual(achieved(this_year), 50)
		january = report("Monthly", f"{year}-01-31", 4)
		report("Monthly", f"{year}-02-28", 4)
		# Another quarter has no monthly report, so its quarterly one counts.
		report("Quarterly", f"{year}-06-30", 7)
		self.assertEqual(achieved(this_year), 15)
		# An annual report written in the next year counts there, where nothing shorter is.
		report("Annual", f"{year + 1}-01-10", 9)
		self.assertEqual(achieved(next_year), 9)

		frappe.set_user(user)
		stats = {s["label"]: s for s in home.get_home()["stats"]}
		self.assertEqual(stats["Field reports this year"]["value"], 5)
		months = month_keys()
		values = next(s for s in home.get_home()["sections"] if s["key"] == "trend")["values"]
		in_window = {(year, 1): 4, (year, 2): 4, (year, 6): 7, (year + 1, 1): 9}
		self.assertEqual(values, [in_window.get((m.year, m.month), 0) for m in months])
		frappe.set_user("Administrator")
		january.delete()
		annual.delete()
		self.assertEqual(achieved(this_year), 11)

		frappe.db.set_value("Mit Missionary Ministry Goal", this_year, "achieved", 999, update_modified=False)
		count_report_periods_once.execute()
		self.assertEqual(achieved(this_year), 11)

	def test_bill_refuses_another_missionarys_residence_and_payer(self):
		_, missionary = make_missionary("records-residence")
		other_user, other = make_missionary("records-residence-other")
		residence = make({"doctype": "Mit Missionary Residence", "missionary": other, "city": "Not Theirs"})
		bill = {"doctype": BILL, "missionary": missionary, "bill_name": "Rent", "bill_type": "Rent"}
		with self.assertRaises(frappe.ValidationError):
			make({**bill, "next_due_date": today(), "residence": residence.name})
		mine = make({**bill, "next_due_date": today()})
		frappe.set_user(other_user)
		with self.assertRaises(frappe.PermissionError):
			home.mark_bill_paid(mine.name)

	def test_health_profile_is_one_per_person_and_named_for_them(self):
		_, missionary = make_missionary("records-health")
		member = make(
			{"doctype": "Mit Missionary Household", "missionary": missionary, "member_name": "Health Child"}
		)
		own = make({"doctype": HEALTH, "missionary": missionary, "blood_type": "O+"})
		child = make({"doctype": HEALTH, "missionary": missionary, "household_member": member.name})
		self.assertEqual(own.person_name, "Log records-health")
		self.assertEqual(child.person_name, "Health Child")
		with self.assertRaises(frappe.ValidationError):
			make({"doctype": HEALTH, "missionary": missionary, "household_member": member.name})

	def test_health_profiles_stay_private(self):
		user, missionary = make_missionary("records-health-private")
		other_user, _ = make_missionary("records-health-private-other")
		care = make_user("health-care", "Member Care")
		admin = make_user("health-org-admin", "Organization Admin")
		serve(care, missionary)
		by_care = make(
			{
				"doctype": HEALTH,
				"missionary": missionary,
				"household_member": make(
					{
						"doctype": "Mit Missionary Household",
						"missionary": missionary,
						"member_name": "Private Child",
					}
				).name,
			}
		)
		frappe.set_user(user)
		own = frappe.get_doc({"doctype": HEALTH, "blood_type": "A+"}).insert()
		self.assertEqual(frappe.get_list(HEALTH, pluck="name"), [own.name])
		frappe.set_user(other_user)
		self.assertEqual(frappe.get_list(HEALTH, pluck="name"), [])
		frappe.set_user(care)
		self.assertTrue({own.name, by_care.name} <= set(frappe.get_list(HEALTH, pluck="name")))
		frappe.set_user(admin)
		self.assertFalse(frappe.has_permission(HEALTH, "read"))

	def test_home_shows_family_and_next_check_in(self):
		user, missionary = make_missionary("records-home")
		member = make(
			{"doctype": "Mit Missionary Household", "missionary": missionary, "member_name": "Home Child"}
		)
		make(
			{
				"doctype": VACCINATION,
				"missionary": missionary,
				"household_member": member.name,
				"vaccine": "Polio",
				"given_on": add_days(today(), -400),
				"booster_due_date": add_days(today(), 20),
			}
		)
		frappe.set_user(user)
		frappe.get_doc(
			{"doctype": CHECK_IN, "check_in_date": today(), "next_check_in_date": add_days(today(), 30)}
		).insert()
		sections = {s["key"]: s for s in home.get_home()["sections"] if s}
		family = sections["family"]["rows"]
		self.assertEqual([r["title"] for r in family], ["Home Child"])
		self.assertIn("Polio", family[0]["meta"])
		self.assertIn("No health profile yet", family[0]["meta"])
		details = [r["meta"] for r in sections["details"]["rows"]]
		self.assertIn("Next member care check-in", details)
		coming = [r["doctype"] for r in sections["coming_up"]["rows"]]
		self.assertTrue({VACCINATION, CHECK_IN} <= set(coming), coming)

	def test_menu_has_three_groups_of_five(self):
		groups, icons = {}, []
		for item in frappe.get_doc("Sidebar", "Missionary").items:
			icons += [item.icon] if item.icon else []
			if item.type == "Section Break":
				groups[item.label] = links = []
			elif groups:
				links.append(item.link_to)
		self.assertEqual(list(groups), ["Family and Health", "Home and Belongings", "Ministry and Growth"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		self.assertEqual(len(icons), len(set(icons)))
