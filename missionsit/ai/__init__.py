# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""AI in missionsit: a governance layer over Flow, Frappe's AI agents.

Flow's defaults suit a business, not missions data: a chat approves its own changes, a chat can be
opened to every Flow user, a public agent lets guests run tools, and a knowledge source copies records
without checking who may read them. Mit Configs AI Settings holds the master switch (switch.py), and
flow_switch.py tightens each default. flow_models.py adds a privacy label to each Flow Model. On a
Frappe without Flow none of the Flow hooks ever run.
"""
