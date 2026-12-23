// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Trips Map: every trip on a map, with its itinerary stops. The form only draws the map
// (public/js/trips_map.island.js); its filters are never saved. Clicking a pin opens the trip.
// A trip's own "Show on map" button opens this form with that trip chosen.

frappe.ui.form.on("Mit Trips Map", {
	refresh(frm) {
		// The form is loaded once and shown again for each trip, so the trip is read here.
		if (frappe.route_options?.trip) {
			frm.doc.trip = frappe.route_options.trip;
			frm.refresh_field("trip");
			frappe.route_options = null;
		}
		frm.disable_save();
		frm.page.set_title(__("Trips Map"));
		frm.page.clear_inner_toolbar();
		frm.add_custom_button(__("Trips"), () => frappe.set_route("List", "Mit Trips"));
		if (frappe.model.can_create("Mit Trips")) {
			frm.add_custom_button(__("New trip"), () => frappe.new_doc("Mit Trips"));
		}
		mountMap(frm);
	},
	show: reload,
	missionary: reload,
	trip: reload,
});

function filtersOf(frm) {
	return {
		show: frm.doc.show || "Upcoming",
		missionary: frm.doc.missionary || "",
		trip: frm.doc.trip || "",
	};
}

function reload(frm) {
	// Filters are the reader's own view, not a change to save.
	frm.doc.__unsaved = 0;
	frm.trips_map?.reload(filtersOf(frm));
}

function mountMap(frm) {
	const wrapper = frm.get_field("map_html").$wrapper;
	if (frm.trips_map && wrapper.find(".mit-tm").length) {
		frm.trips_map.reload(filtersOf(frm));
		return;
	}
	frm.trips_map?.destroy();
	const target = $("<div></div>").appendTo(wrapper.empty())[0];
	import(`/assets/missionsit/js/trips_map.island.js?v=${Date.now()}`)
		.then((mod) => {
			frm.trips_map = mod.mount(target, { height: "calc(100vh - 300px)", filters: filtersOf(frm) });
		})
		.catch((err) => {
			$(target).html(
				`<div class="text-muted" style="padding: 48px 0; text-align: center">${frappe.utils.escape_html(
					__("The trips map could not load: {0}", [err.message || err]),
				)}</div>`,
			);
		});
}
