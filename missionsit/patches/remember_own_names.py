# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give each Missionary and Tentmaker who has a login the user default that fills their own name into new
records (missionsit.own_names). Running it again changes nothing.
"""

import frappe

from missionsit.missionary_scope import MISSIONARY
from missionsit.own_names import remember_own_names
from missionsit.tentmaker_scope import TENTMAKER


def execute():
	users = set()
	for doctype in (MISSIONARY, TENTMAKER):
		users.update(frappe.get_all(doctype, filters={"user": ["is", "set"]}, pluck="user"))
	for user in users:
		remember_own_names(user)
