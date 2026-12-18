// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Trips home: the desk page that mounts the shared module home island. What it shows comes
// from get_home in trips.py; how it looks lives in public/js/module_home.island.js.
// Under it, the trips map (public/js/trips_map.island.js), which stays hidden until a trip has a pin.

frappe.pages["trips"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Trips"),
		single_column: true,
	});
	const version = Date.now();
	const mountPoint = $("<div></div>").appendTo(page.body)[0];
	const mapPoint = $(`
		<section class="mit-trips-map" style="margin: 24px 0 48px" hidden>
			<div style="display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 10px">
				<h4 style="margin: 0">${__("Trips map")}</h4>
				<a class="mit-trips-map__open" href="#">${__("Open the full map")}</a>
			</div>
			<div class="mit-trips-map__body"></div>
		</section>`).appendTo(page.body);
	mapPoint.find(".mit-trips-map__open").on("click", (e) => {
		e.preventDefault();
		frappe.set_route("Form", "Mit Trips Map");
	});

	import(`/assets/missionsit/js/module_home.island.js?v=${version}`)
		.then((mod) => {
			wrapper.home = mod.mount(mountPoint, {
				method: "missionsit.mit_trips.page.trips.trips.get_home",
				module: "trips",
				title: __("Trips"),
				version,
			});
		})
		.catch((err) => {
			$(mountPoint).html(
				`<div class="text-muted" style="padding: 48px 0; text-align: center">${frappe.utils.escape_html(
					__("The Trips home could not load: {0}", [err.message || err]),
				)}</div>`,
			);
		});

	import(`/assets/missionsit/js/trips_map.island.js?v=${version}`)
		.then((mod) => {
			wrapper.tripsMap = mod.mount(mapPoint.find(".mit-trips-map__body")[0], {
				height: "26rem",
				compact: true,
				onLoad(data) {
					mapPoint.prop("hidden", !data.trips.length);
				},
			});
		})
		.catch(() => mapPoint.prop("hidden", true));
};

frappe.pages["trips"].on_page_show = function (wrapper) {
	wrapper.home?.reload?.();
	wrapper.tripsMap?.reload?.();
};
