// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Only the trip's own team can be chosen, and the trip's emergency plan is a click away.

frappe.ui.form.on("Mit Trips Incident", {
	setup(frm) {
		frm.set_query("participant", () => ({ filters: { trip: frm.doc.trip } }));
	},
	refresh(frm) {
		frm.trigger("show_plan");
	},
	trip(frm) {
		frm.trigger("show_plan");
	},
	show_plan(frm) {
		if (!frm.doc.trip) return;
		frappe.db.get_value("Mit Trips", frm.doc.trip, "emergency_status").then(({ message }) => {
			if (!message) return;
			const link = `<a href="/desk/mit-trips/${encodeURIComponent(frm.doc.trip)}">${__("Open the emergency plan on the trip's Plan tab")}</a>`;
			frm.dashboard.set_headline(link, message.emergency_status === "Ready" ? "green" : "orange");
		});
	},
});
