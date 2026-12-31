# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Set Member Signups to what the site allows: it did nothing before, so it could say On while Website Settings
refused every signup. No site starts or stops taking signups here."""

from missionsit.mit_configs.doctype.mit_configs_web_app_settings.mit_configs_web_app_settings import (
	read_signups,
)


def execute():
	read_signups()
