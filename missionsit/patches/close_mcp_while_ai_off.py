# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Close Frappe's MCP server on a site that had missionsit before the AI switch, and tell each System
Manager why. A Frappe update turned MCP on for every site; it stays closed until an admin turns on AI in
Mit Configs AI Settings.
"""

from missionsit.ai.switch import close_mcp_and_tell_system_managers


def execute():
	close_mcp_and_tell_system_managers()
