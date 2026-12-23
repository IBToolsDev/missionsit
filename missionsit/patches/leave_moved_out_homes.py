# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Untick Current Home on residences with a Moved Out On date that has come. The daily job does so from now
on."""

from missionsit.mit_missionary.doctype.mit_missionary_residence.mit_missionary_residence import (
	leave_moved_out_homes,
)


def execute():
	leave_moved_out_homes()
