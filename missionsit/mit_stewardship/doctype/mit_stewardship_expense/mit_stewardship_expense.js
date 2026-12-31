// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Expense: a Trip Leader chooses the trip, and saving fills in its missionary (fill_trip_missionary in
// mit_trips.py), because they cannot open the missionaries.

const OTHER_ROLES = ["Missionary", "Organization Admin", "System Manager"];

frappe.ui.form.on("Mit Stewardship Expense", {
	refresh(frm) {
		const roles = frappe.user_roles;
		if (!roles.includes("Trip Leader") || OTHER_ROLES.some((role) => roles.includes(role))) return;
		frm.set_df_property("missionary", "read_only", 1);
		frm.toggle_reqd("missionary", false);
		frm.toggle_reqd("trip", true);
	},
});
