# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Start Mit Configs AI Settings on a site that had missionsit before it: block the recommended doctypes
from Flow knowledge, add the privacy label to Flow Model, and turn off Auto Sync on the knowledge sources
that may no longer read. AI stays off until an admin turns it on.
"""

from missionsit.ai.flow_models import add_privacy_label_field
from missionsit.ai.flow_switch import fill_blocked_knowledge_doctypes, pause_knowledge_sync


def execute():
	fill_blocked_knowledge_doctypes()
	add_privacy_label_field()
	pause_knowledge_sync()
