// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Trip: buttons to see the trip and its itinerary on the Trips Map and to print its Emergency Card, and to plan
// a team meeting or an activity, book a group flight, add a local contact, record an incident, write an update
// or the report, and record an expense (kept in Stewardship, naming the trip).
// Duties, team gear and the phone tree go only to this trip's team.

frappe.ui.form.on("Mit Trips", {
	setup(frm) {
		const team = () => ({ filters: { trip: frm.doc.name } });
		frm.set_query("participant", "duties", team);
		frm.set_query("assigned_to", "gear", team);
		frm.set_query("caller", "phone_tree", team);
		frm.set_query("calls", "phone_tree", team);
	},
	refresh(frm) {
		// When Spent So Far leaves out expenses in other currencies.
		frm.set_intro(frm.doc.__onload?.left_out, "orange");
		if (frm.is_new()) return;
		frm.add_custom_button(__("Show on map"), () => {
			frappe.route_options = { trip: frm.doc.name };
			frappe.set_route("Form", "Mit Trips Map");
		});
		if (frappe.model.can_create("Mit Trips Meeting")) {
			frm.add_custom_button(__("Plan a team meeting"), () => frappe.new_doc("Mit Trips Meeting", { trip: frm.doc.name }), __("Create"));
		}
		if (frappe.model.can_create("Mit Trips Incident")) {
			frm.add_custom_button(__("Record an incident"), () => frappe.new_doc("Mit Trips Incident", { trip: frm.doc.name }), __("Create"));
		}
		if (frappe.model.can_create("Mit Trips Activity")) {
			frm.add_custom_button(__("Plan an activity"), () => frappe.new_doc("Mit Trips Activity", { trip: frm.doc.name }), __("Create"));
		}
		if (frappe.model.can_create("Mit Trips Flight")) {
			frm.add_custom_button(__("Book a group flight"), () => frappe.new_doc("Mit Trips Flight", { trip: frm.doc.name }), __("Create"));
		}
		if (frappe.model.can_create("Mit Trips Local Contact")) {
			frm.add_custom_button(__("Add a local contact"), () => frappe.new_doc("Mit Trips Local Contact", { trip: frm.doc.name }), __("Create"));
		}
		frm.add_custom_button(__("Emergency Card"), () =>
			window.open(
				`/printview?doctype=${encodeURIComponent(frm.doctype)}&name=${encodeURIComponent(frm.doc.name)}` +
					`&format=${encodeURIComponent("Emergency Card")}&trigger_print=1`,
			),
		);
		if (frappe.model.can_create("Mit Trips Update")) {
			frm.add_custom_button(__("Write an update"), () => frappe.new_doc("Mit Trips Update", { trip: frm.doc.name }), __("Create"));
		}
		if (frappe.model.can_create("Mit Stewardship Expense")) {
			frm.add_custom_button(
				__("Record an expense"),
				() => frappe.new_doc("Mit Stewardship Expense", { trip: frm.doc.name, missionary: frm.doc.missionary }),
				__("Create"),
			);
		}
		if (frappe.model.can_create("Mit Trips Report") && frm.doc.status === "Completed") {
			frm.add_custom_button(__("Write the report"), () => frappe.new_doc("Mit Trips Report", { trip: frm.doc.name }), __("Create"));
		}
	},
});
