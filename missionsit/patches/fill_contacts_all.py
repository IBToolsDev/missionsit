# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give every contact made before All Contacts its row there. New and changed contacts keep their own rows
from then on (missionsit.mit_contacts.all_contacts).
"""

from missionsit.mit_contacts.all_contacts import fill_all


def execute():
	fill_all()
