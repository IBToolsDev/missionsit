// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).
//
// Trips map: every trip the reader may see, pinned by status, with each trip's itinerary stops
// numbered and joined in order. Shared by the Mit Trips Map form and the Trips desk home. The pins
// come from get_trip_map in mit_trips_map.py; clicking a trip or a stop opens the trip.
//
// Leaflet loads the same way as the church map's (deputation_church_map.island.js), so no build
// step is needed.

import { loadLeaflet } from "./deputation_church_map.island.js";

const METHOD = "missionsit.mit_trips.doctype.mit_trips_map.mit_trips_map.get_trip_map";
const TRIP = "Mit Trips";

// The pin's colour says where the trip stands.
const TONES = {
	Planning: { color: "#6b7280", label: __("Planning") },
	Open: { color: "#2d4e9c", label: __("Open") },
	Full: { color: "#a8741c", label: __("Full") },
	Completed: { color: "#3e7a5c", label: __("Completed") },
};

const STYLES = `
.mit-tm__map { width: 100%; border-radius: var(--border-radius-md, 8px); border: 1px solid var(--border-color, #e2e6e9); background: #f2f3f0; isolation: isolate; z-index: 0; }
.mit-tm__status { padding: 24px 0; text-align: center; }
.mit-tm__legend { display: flex; flex-wrap: wrap; gap: 6px 18px; align-items: center; padding: 10px 2px 0; font-size: var(--text-sm, 13px); }
.mit-tm__total { font-weight: 600; }
.mit-tm__key { display: inline-flex; align-items: center; gap: 6px; }
.mit-tm__dot { width: 10px; height: 10px; border-radius: 50%; border: 1.5px solid #fff; box-shadow: 0 0 0 1px rgba(20, 33, 61, 0.25); }
.mit-tm__tip { line-height: 1.45; }
.mit-tm__hint { color: #6b7280; font-size: 11px; }
.mit-tm__pin { border: 2px solid #fff; border-radius: 50%; box-shadow: 0 1px 4px rgba(20, 33, 61, 0.4); cursor: pointer; }
.mit-tm__stop { display: grid; place-items: center; border-radius: 50%; border: 2px solid #fff; box-shadow: 0 1px 3px rgba(20, 33, 61, 0.35); cursor: pointer; }
.mit-tm__stop span { color: #fff; font: 700 10px/1 var(--font-stack, system-ui, sans-serif); }
`;

function ensureStyles() {
	if (document.getElementById("mit-tm-css")) return;
	const style = document.createElement("style");
	style.id = "mit-tm-css";
	style.textContent = STYLES;
	document.head.appendChild(style);
}

function escape(text) {
	return frappe.utils.escape_html(text == null ? "" : String(text));
}

function day(date) {
	return date ? frappe.datetime.str_to_user(date) : "";
}

function toneOf(trip) {
	return TONES[trip.status] || TONES.Planning;
}

function tripTip(t) {
	const dates =
		t.start_date && t.end_date ? __("{0} to {1}", [day(t.start_date), day(t.end_date)]) : day(t.start_date || t.end_date);
	return [
		`<strong>${escape(t.title)}</strong>`,
		escape([t.destination, dates].filter(Boolean).join(" · ")),
		escape([__(t.status), t.missionary].filter(Boolean).join(" · ")),
		t.stops.length ? escape(t.stops.length === 1 ? __("1 stop") : __("{0} stops", [t.stops.length])) : "",
		`<span class="mit-tm__hint">${escape(__("Click to open the trip"))}</span>`,
	]
		.filter(Boolean)
		.join("<br>");
}

function stopTip(t, s) {
	return [
		`<strong>${escape(s.index)}. ${escape(s.place)}</strong>`,
		escape([day(s.date), s.activity].filter(Boolean).join(" · ")),
		`<span class="mit-tm__hint">${escape(t.title)}</span>`,
	]
		.filter(Boolean)
		.join("<br>");
}

function openTrip(name, newTab) {
	if (newTab) window.open(frappe.utils.get_form_link(TRIP, name), "_blank");
	else frappe.set_route("Form", TRIP, name);
}

/**
 * Mount the trips map into *target*.
 *
 * options.height    the map's height (CSS), default 30rem
 * options.filters   { show, missionary, trip } as the form's fields name them
 * options.compact   true on the desk home: hide the whole block when no trip has a pin
 * options.onLoad    called with the server's reply after each load
 *
 * Returns { reload(filters), destroy() }.
 */
export function mount(target, options = {}) {
	const el = typeof target === "string" ? document.querySelector(target) : target;
	ensureStyles();
	el.classList.add("mit-tm");
	el.innerHTML = `
		<div class="mit-tm__status text-muted">${escape(__("Loading the trips map…"))}</div>
		<div class="mit-tm__map" style="height: ${options.height || "30rem"}" hidden></div>
		<div class="mit-tm__legend" hidden></div>`;
	const status = el.querySelector(".mit-tm__status");
	const box = el.querySelector(".mit-tm__map");
	const legend = el.querySelector(".mit-tm__legend");

	let L = null;
	let map = null;
	let layer = null;
	let resize = null;
	let filters = { ...(options.filters || {}) };
	let loadId = 0;

	function say(text) {
		status.hidden = !text;
		status.textContent = text || "";
	}

	function ensureMap() {
		if (map) return;
		box.hidden = false;
		map = L.map(box, { center: [24, 10], zoom: 2, zoomSnap: 0.25, maxZoom: 18, wheelPxPerZoomLevel: 90 });
		L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
			maxZoom: 19,
			noWrap: true,
			attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
		}).addTo(map);
		resize = new ResizeObserver(() => map.invalidateSize());
		resize.observe(box);
	}

	function clickable(marker, name) {
		marker.on("click", (event) => {
			const e = event.originalEvent || {};
			openTrip(name, e.metaKey || e.ctrlKey);
		});
		return marker;
	}

	function tripLayers(t) {
		const color = toneOf(t).color;
		const layers = [];
		if (t.stops.length > 1) {
			layers.push(
				L.polyline(
					t.stops.map((s) => [s.lat, s.lng]),
					{ color, weight: 3, opacity: 0.7, dashArray: "6 6" },
				),
			);
		}
		for (const s of t.stops) {
			layers.push(
				clickable(
					L.marker([s.lat, s.lng], {
						icon: L.divIcon({
							className: "mit-tm__stop",
							html: `<span style="background:${color};width:100%;height:100%;display:grid;place-items:center;border-radius:50%">${escape(s.index)}</span>`,
							iconSize: [20, 20],
							iconAnchor: [10, 10],
						}),
						keyboard: false,
					}).bindTooltip(stopTip(t, s), { direction: "top", offset: [0, -10], className: "mit-tm__tip" }),
					t.id,
				),
			);
		}
		// With stops, the trip's own pin would sit on one of them; draw it only when the trip has none.
		if (!t.stops.length) {
			layers.push(
				clickable(
					L.marker([t.lat, t.lng], {
						icon: L.divIcon({
							className: "mit-tm__pin",
							html: `<div style="width:100%;height:100%;border-radius:50%;background:${color}"></div>`,
							iconSize: [16, 16],
							iconAnchor: [8, 8],
						}),
						alt: t.title,
						keyboard: false,
						zIndexOffset: 1000,
					}).bindTooltip(tripTip(t), { direction: "top", offset: [0, -8], className: "mit-tm__tip" }),
					t.id,
				),
			);
		} else {
			// The first stop also carries the trip's own tooltip, so the trip is easy to find.
			layers[layers.length - t.stops.length].bindTooltip(
				`${tripTip(t)}<br>${stopTip(t, t.stops[0])}`,
				{ direction: "top", offset: [0, -10], className: "mit-tm__tip" },
			);
		}
		return layers;
	}

	function draw(trips) {
		layer?.remove();
		layer = L.featureGroup(trips.flatMap(tripLayers)).addTo(map);
		const bounds = layer.getBounds();
		if (!trips.length || !bounds.isValid()) map.setView([24, 10], 2);
		else map.fitBounds(bounds, { padding: [28, 28], maxZoom: 9 });
	}

	function drawLegend(data) {
		const counts = {};
		for (const t of data.trips) counts[t.status] = (counts[t.status] || 0) + 1;
		legend.hidden = false;
		legend.innerHTML = [
			`<span class="mit-tm__total">${escape(
				data.trips.length === 1 ? __("1 trip") : __("{0} trips", [data.trips.length]),
			)}</span>`,
			...Object.entries(TONES)
				.filter(([key]) => counts[key])
				.map(
					([key, t]) =>
						`<span class="mit-tm__key"><span class="mit-tm__dot" style="background:${t.color}"></span>${escape(t.label)} <span class="text-muted">${counts[key]}</span></span>`,
				),
			data.unplaced
				? `<span class="text-muted">${escape(
						data.unplaced === 1 ? __("1 trip without a map location") : __("{0} trips without a map location", [data.unplaced]),
				  )}</span>`
				: "",
		].join("");
	}

	async function load() {
		const id = ++loadId;
		say(__("Loading the trips map…"));
		let data;
		try {
			[L, data] = await Promise.all([L || loadLeaflet(), frappe.xcall(METHOD, filters, "GET")]);
		} catch (err) {
			if (id === loadId) say(__("The trips map could not load: {0}", [err?.message || __("Unknown error")]));
			return;
		}
		if (id !== loadId) return;
		options.onLoad?.(data);
		if (options.compact && !data.trips.length) {
			el.hidden = true;
			return;
		}
		el.hidden = false;
		try {
			ensureMap();
			draw(data.trips);
		} catch (err) {
			console.error("Trips map", err);
			say(__("The trips map could not draw: {0}", [err?.message || __("Unknown error")]));
			return;
		}
		drawLegend(data);
		say(data.trips.length ? "" : __("No trip with a map location matches these filters. Add a Map Location to a trip or its stops."));
		setTimeout(() => map.invalidateSize(), 0);
	}

	load();

	return {
		reload(next) {
			if (next) filters = { ...filters, ...next };
			return load();
		},
		destroy() {
			loadId++;
			resize?.disconnect();
			map?.remove();
			map = null;
		},
	};
}
