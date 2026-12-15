// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Configs AI Settings", {
	refresh(frm) {
		render_connected_apps(frm);
	},

	use_recommended_list(frm) {
		frappe.call({
			method: "missionsit.ai.flow_switch.use_recommended_knowledge_doctypes",
			freeze: true,
			callback(r) {
				frappe.show_alert({
					message: __("Added {0} doctypes to Blocked from Flow Knowledge.", [r.message]),
					indicator: "green",
				});
				frm.reload_doc();
			},
		});
	},
});

function render_connected_apps(frm) {
	const onload = frm.doc.__onload || {};
	const apps = onload.connected_apps || [];
	const settings_link = `<a href="/desk/system-settings">${__("System Settings")}</a>`;
	const how = frm.doc.enabled
		? __("Turn MCP on or off with Enable MCP in {0}, on the AI Agents tab.", [settings_link])
		: __("Turn on AI above first. Then turn MCP on with Enable MCP in {0}, on the AI Agents tab.", [
				settings_link,
		  ]);
	const status = `<p>
		<span class="indicator-pill ${onload.mcp_open ? "green" : "gray"}">
			${onload.mcp_open ? __("MCP is open") : __("MCP is closed")}
		</span>
	</p>
	<p class="text-muted">${how}</p>`;
	let body = `<p class="text-muted">${__("No AI app is connected.")}</p>`;
	if (apps.length) {
		const rows = apps
			.map((app) => {
				const tokens = `/desk/oauth-bearer-token?user=${encodeURIComponent(app.user)}&client=${encodeURIComponent(app.client)}`;
				return `<tr>
					<td>${frappe.utils.escape_html(app.app_name)}</td>
					<td>${frappe.utils.escape_html(app.user)}</td>
					<td>${frappe.datetime.str_to_user(app.first_used)}</td>
					<td>${frappe.datetime.str_to_user(app.last_used)}</td>
					<td><a href="${tokens}">${__("Revoke")}</a></td>
				</tr>`;
			})
			.join("");
		body = `<table class="table table-bordered table-sm">
			<thead><tr>
				<th>${__("App")}</th><th>${__("User")}</th><th>${__("First Connected")}</th>
				<th>${__("Last Used")}</th><th></th>
			</tr></thead>
			<tbody>${rows}</tbody>
		</table>`;
	}
	frm.get_field("connected_apps_html").$wrapper.html(status + body);
}
