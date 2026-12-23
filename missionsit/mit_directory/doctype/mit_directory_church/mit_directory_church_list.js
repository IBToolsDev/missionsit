// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.listview_settings["Mit Directory Church"] = {
	// Who may not read a church's private fields (permission level 1) opens no church, see has_permission in
	// mit_directory_church.py. The list says so, and its rows lead nowhere.
	onload(listview) {
		if (frappe.perm.has_perm(listview.doctype, 1, "read")) return;
		listview.get_form_link = () => frappe.utils.generate_route({ type: "doctype", name: listview.doctype });
		$(`<p class="text-muted small px-3 mb-2">`)
			.text(
				__(
					"This list shows what every member may see. A church's full profile opens only for missionaries with approved access to the directory and for the church's own account.",
				),
			)
			.insertBefore(listview.$frappe_list);
	},
};
