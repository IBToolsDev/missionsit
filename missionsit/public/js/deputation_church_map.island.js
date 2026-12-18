// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).
//
// Deputation church map: the Church Directory on a map, for missionaries seeking support.
// Shared by the Mit Deputation Church Map form and the Deputation desk home. The pins come from
// get_church_map in mit_deputation_church_map.py; clicking one opens that church's profile.
// mountRoute, further down, draws one Route Plan the same way.
//
// Leaflet is the desk's own when it has loaded it (the Geolocation field uses it), otherwise it
// is pulled from esm.sh, the same as the module home's Vue, so no build step is needed. Nearby
// churches gather into clusters until you zoom in (Leaflet.markercluster, also from esm.sh, as
// the portal's map does); if the plugin cannot load, every church is a dot on one canvas instead.

const METHOD = "missionsit.mit_deputation.doctype.mit_deputation_church_map.mit_deputation_church_map.get_church_map";
const LEAFLET = "1.9.4";
const MARKERCLUSTER = "1.5.3";
const PROFILE = "Mit Directory Church";

// The pin's colour says where the reader stands with the church.
const TONES = {
	none: { color: "#2d4e9c", label: __("Not visited") },
	planned: { color: "#a8741c", label: __("Visit planned") },
	visited: { color: "#3e7a5c", label: __("Visited") },
};

const WORLD = [
	[-60, -180],
	[84, 180],
];

let leaflet = null;

export async function loadLeaflet() {
	if (!leaflet) leaflet = loadLeafletOnce();
	return leaflet;
}

async function loadLeafletOnce() {
	let L = window.L?.map ? window.L : null;
	if (!L) {
		ensureStylesheet("mit-leaflet-css", `https://esm.sh/leaflet@${LEAFLET}/dist/leaflet.css`);
		const mod = await import(`https://esm.sh/leaflet@${LEAFLET}`);
		L = mod.default || mod;
		// The cluster plugin attaches itself to a global L.
		window.L = L;
	}
	if (!L.markerClusterGroup) {
		ensureStylesheet("mit-markercluster-css", `https://esm.sh/leaflet.markercluster@${MARKERCLUSTER}/dist/MarkerCluster.css`);
		await loadScript(`https://esm.sh/leaflet.markercluster@${MARKERCLUSTER}/dist/leaflet.markercluster.js?raw`).catch(() => {});
	}
	return L;
}

function loadScript(src) {
	return new Promise((resolve, reject) => {
		const script = document.createElement("script");
		script.src = src;
		script.onload = resolve;
		script.onerror = () => reject(new Error(`Could not load ${src}`));
		document.head.appendChild(script);
	});
}

function ensureStylesheet(id, href) {
	if (document.getElementById(id)) return;
	const link = document.createElement("link");
	link.id = id;
	link.rel = "stylesheet";
	link.href = href;
	document.head.appendChild(link);
}

// The map's own few styles, once per page.
const STYLES = `
.mit-dcm__map { width: 100%; border-radius: var(--border-radius-md, 8px); border: 1px solid var(--border-color, #e2e6e9); background: #f2f3f0; isolation: isolate; z-index: 0; }
.mit-dcm__status { padding: 24px 0; text-align: center; }
.mit-dcm__legend { display: flex; flex-wrap: wrap; gap: 6px 18px; align-items: center; padding: 10px 2px 0; font-size: var(--text-sm, 13px); }
.mit-dcm__total { font-weight: 600; }
.mit-dcm__key { display: inline-flex; align-items: center; gap: 6px; }
.mit-dcm__dot { width: 10px; height: 10px; border-radius: 50%; border: 1.5px solid #fff; box-shadow: 0 0 0 1px rgba(20, 33, 61, 0.25); }
.mit-dcm__tip { line-height: 1.45; }
.mit-dcm__hint { color: #6b7280; font-size: 11px; }
.leaflet-interactive { cursor: pointer; }
.mit-dcm__pin { border: 2px solid #fff; border-radius: 50%; box-shadow: 0 1px 3px rgba(20, 33, 61, 0.35); cursor: pointer; }
.mit-dcm__stop { display: grid; place-items: center; border-radius: 50%; background: #2d4e9c; border: 2px solid #fff; box-shadow: 0 1px 4px rgba(20, 33, 61, 0.4); cursor: pointer; }
.mit-dcm__stop span { color: #fff; font: 700 11px/1 var(--font-stack, system-ui, sans-serif); }
.mit-dcm__cluster { display: grid; place-items: center; border-radius: 50%; background: rgba(45, 78, 156, 0.25); }
.mit-dcm__cluster span { display: grid; place-items: center; width: calc(100% - 8px); height: calc(100% - 8px); border-radius: 50%; background: #2d4e9c; color: #fff; font: 600 12px/1 var(--font-stack, system-ui, sans-serif); font-variant-numeric: tabular-nums; }
`;

function ensureStyles() {
	if (document.getElementById("mit-dcm-css")) return;
	const style = document.createElement("style");
	style.id = "mit-dcm-css";
	style.textContent = STYLES;
	document.head.appendChild(style);
}

function escape(text) {
	return frappe.utils.escape_html(text == null ? "" : String(text));
}

function place(c) {
	return [c.city, c.state_province, c.country].filter(Boolean).join(", ");
}

function tooltip(c) {
	const lines = [`<strong>${escape(c.name)}</strong>`];
	if (c.pastor_name) lines.push(escape(__("Pastor {0}", [c.pastor_name])));
	if (place(c)) lines.push(escape(place(c)));
	if (c.visit) {
		const when = c.visit.date ? frappe.datetime.str_to_user(c.visit.date) : "";
		const what = c.visit.status === "Planned" ? __("Visit planned {0}", [when]) : __("Last visit {0}", [when]);
		lines.push(escape(c.visit.outcome ? `${what} · ${__(c.visit.outcome)}` : what));
	}
	if (c.accommodations?.length) lines.push(escape(c.accommodations.map((a) => __(a)).join(", ")));
	lines.push(`<span class="mit-dcm__hint">${escape(c.last_verified ? __("Verified") : __("Not verified yet"))} · ${escape(__("Click to open the profile"))}</span>`);
	return lines.join("<br>");
}

function openProfile(c, newTab) {
	if (!c.id) return;
	if (newTab) window.open(frappe.utils.get_form_link(PROFILE, c.id), "_blank");
	else frappe.set_route("Form", PROFILE, c.id);
}

/**
 * Mount the church map into *target*.
 *
 * options.height    the map's height (CSS), default 32rem
 * options.filters   { view, accommodation, visits } as the form's fields name them
 * options.compact   true on the desk home: hide the whole block unless the map is for the reader
 * options.onLoad    called with the server's reply after each load
 *
 * Returns { reload(filters), destroy() }.
 */
export function mount(target, options = {}) {
	const el = typeof target === "string" ? document.querySelector(target) : target;
	ensureStyles();
	el.classList.add("mit-dcm");
	el.innerHTML = `
		<div class="mit-dcm__status text-muted">${escape(__("Loading the church map…"))}</div>
		<div class="mit-dcm__map" style="height: ${options.height || "32rem"}" hidden></div>
		<div class="mit-dcm__legend" hidden></div>`;
	const status = el.querySelector(".mit-dcm__status");
	const box = el.querySelector(".mit-dcm__map");
	const legend = el.querySelector(".mit-dcm__legend");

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
		map = L.map(box, {
			center: [24, 10],
			zoom: 2,
			zoomSnap: 0.25,
			maxZoom: 18,
			maxBounds: L.latLngBounds(WORLD).pad(0.05),
			maxBoundsViscosity: 1,
			wheelPxPerZoomLevel: 90,
		});
		L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
			maxZoom: 19,
			noWrap: true,
			attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
		}).addTo(map);
		resize = new ResizeObserver(() => map.invalidateSize());
		resize.observe(box);
	}

	function clusterIcon(cluster) {
		const count = cluster.getChildCount();
		const size = count < 10 ? 30 : count < 100 ? 36 : count < 1000 ? 44 : 52;
		const label = count >= 1000 ? `${(count / 1000).toFixed(count >= 10000 ? 0 : 1)}k` : String(count);
		return L.divIcon({ html: `<span>${label}</span>`, className: "mit-dcm__cluster", iconSize: [size, size] });
	}

	const pins = {};
	function pinFor(state) {
		if (!pins[state]) {
			const tone = TONES[state] || TONES.none;
			pins[state] = L.divIcon({
				className: "mit-dcm__pin",
				html: `<div style="width:100%;height:100%;border-radius:50%;background:${tone.color}"></div>`,
				iconSize: [12, 12],
				iconAnchor: [6, 6],
			});
		}
		return pins[state];
	}

	function whenClicked(marker, c) {
		marker.on("click", (event) => {
			const e = event.originalEvent || {};
			openProfile(c, e.metaKey || e.ctrlKey);
		});
		return marker;
	}

	// Nearby churches gather into clusters; a click on one flies in two to five levels, centred on
	// it, so a cluster spread far apart still visibly opens up.
	function clustered(churches) {
		const group = L.markerClusterGroup({
			chunkedLoading: true,
			showCoverageOnHover: false,
			spiderfyOnMaxZoom: true,
			maxClusterRadius: 50,
			iconCreateFunction: clusterIcon,
			zoomToBoundsOnClick: false,
		});
		group.on("clusterclick", (event) => {
			const cluster = event.layer;
			const max = map.getMaxZoom();
			if (map.getZoom() >= max) return cluster.spiderfy();
			const zoom = map.getZoom();
			const fit = map.getBoundsZoom(cluster.getBounds(), false, L.point(48, 48));
			map.flyTo(cluster.getLatLng(), Math.min(max, zoom + 5, Math.max(zoom + 2, fit)), { duration: 0.6 });
		});
		group.addLayers(
			churches.map((c) =>
				whenClicked(
					L.marker([c.lat, c.lng], { icon: pinFor(c.visit_state), alt: c.name, keyboard: false }).bindTooltip(
						tooltip(c),
						{ direction: "top", offset: [0, -6], className: "mit-dcm__tip" },
					),
					c,
				),
			),
		);
		return group;
	}

	// Without the cluster plugin: every church as a dot on one canvas, which stays quick.
	function dots(churches) {
		const renderer = L.canvas({ padding: 0.5, tolerance: 4 });
		return L.featureGroup(
			churches.map((c) =>
				whenClicked(
					L.circleMarker([c.lat, c.lng], {
						renderer,
						radius: c.visit_state === "none" ? 5 : 6,
						weight: 1.5,
						color: "#ffffff",
						fillColor: (TONES[c.visit_state] || TONES.none).color,
						fillOpacity: 1,
					}).bindTooltip(tooltip(c), { direction: "top", offset: [0, -6], className: "mit-dcm__tip" }),
					c,
				),
			),
		);
	}

	function draw(churches) {
		layer?.remove();
		layer = null;
		if (L.markerClusterGroup) {
			try {
				layer = clustered(churches).addTo(map);
			} catch (err) {
				// An older Leaflet than the cluster plugin expects: draw plain dots instead.
				console.warn("Church map: clustering failed, drawing dots", err);
				layer?.remove();
				layer = null;
			}
		}
		if (!layer) layer = dots(churches).addTo(map);
		const bounds = layer.getBounds();
		if (!churches.length || !bounds.isValid()) map.setView([24, 10], 2);
		else if (bounds.getEast() - bounds.getWest() > 180) map.setView([24, 10], 2);
		else map.fitBounds(bounds, { padding: [24, 24], maxZoom: 11 });
	}

	function drawLegend(data) {
		const counts = { none: 0, planned: 0, visited: 0 };
		for (const c of data.churches) counts[c.visit_state] = (counts[c.visit_state] || 0) + 1;
		legend.hidden = false;
		legend.innerHTML = [
			`<span class="mit-dcm__total">${escape(
				data.churches.length === 1 ? __("1 church") : __("{0} churches", [data.churches.length.toLocaleString()]),
			)}</span>`,
			...Object.entries(TONES).map(
				([key, t]) =>
					`<span class="mit-dcm__key"><span class="mit-dcm__dot" style="background:${t.color}"></span>${escape(t.label)} <span class="text-muted">${counts[key].toLocaleString()}</span></span>`,
			),
		].join("");
	}

	async function load() {
		const id = ++loadId;
		say(__("Loading the church map…"));
		let data;
		try {
			[L, data] = await Promise.all([L || loadLeaflet(), frappe.xcall(METHOD, filters, "GET")]);
		} catch (err) {
			if (id !== loadId) return;
			say(__("The church map could not load: {0}", [err.message || err]));
			return;
		}
		if (id !== loadId) return;
		options.onLoad?.(data);
		if (data.access !== "ok") {
			box.hidden = true;
			legend.hidden = true;
			if (options.compact && data.access === "not_for_you") {
				el.hidden = true;
				return;
			}
			say(
				data.message ||
					__("The church map is for missionaries raising support, to share what each has gathered from the churches they visit."),
			);
			return;
		}
		el.hidden = false;
		try {
			ensureMap();
			draw(data.churches);
		} catch (err) {
			console.error("Church map", err);
			say(__("The church map could not draw: {0}", [err.message || err]));
			return;
		}
		drawLegend(data);
		say(data.churches.length ? "" : __("No church with a map location matches these filters."));
		// The box may have been laid out while hidden.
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

// --- Route Plan map ----------------------------------------------------------------------------

const ROUTE_METHOD = "missionsit.mit_deputation.doctype.mit_deputation_route_plan.mit_deputation_route_plan.get_route_map";
const ROUTE_COLOR = "#2d4e9c";
const STAY_COLOR = "#3e7a5c";

/**
 * Draw one Route Plan into *target*: its stops numbered in order and joined by a line, and the
 * churches near the route that offer a place to stay. Clicking either opens the church.
 *
 * options.name     the Route Plan
 * options.height   the map's height (CSS), default 26rem
 *
 * Returns { reload(), destroy() }.
 */
export function mountRoute(target, options = {}) {
	ensureStyles();
	const el = typeof target === "string" ? document.querySelector(target) : target;
	el.classList.add("mit-dcm");
	el.innerHTML = `
		<div class="mit-dcm__status text-muted">${escape(__("Loading the route…"))}</div>
		<div class="mit-dcm__map" style="height: ${options.height || "26rem"}" hidden></div>
		<div class="mit-dcm__legend" hidden></div>`;
	const status = el.querySelector(".mit-dcm__status");
	const box = el.querySelector(".mit-dcm__map");
	const legend = el.querySelector(".mit-dcm__legend");
	let map = null;
	let resize = null;
	let loadId = 0;

	function say(text) {
		status.hidden = !text;
		status.textContent = text || "";
	}

	async function load() {
		const id = ++loadId;
		let L, data;
		try {
			[L, data] = await Promise.all([loadLeaflet(), frappe.xcall(ROUTE_METHOD, { name: options.name }, "GET")]);
		} catch (err) {
			if (id === loadId) say(__("The route map could not load: {0}", [err.message || err]));
			return;
		}
		if (id !== loadId) return;
		const located = data.stops.filter((s) => s.lat !== null && s.lat !== undefined);
		if (!data.stops.length) return say(__("Add the churches on this trip under Stops, then save."));
		if (!located.length) return say(__("None of these churches has a map location yet."));

		map?.remove();
		box.hidden = false;
		map = L.map(box, { zoomSnap: 0.25, maxZoom: 18, wheelPxPerZoomLevel: 90 });
		L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
			maxZoom: 19,
			attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
		}).addTo(map);
		resize?.disconnect();
		resize = new ResizeObserver(() => map.invalidateSize());
		resize.observe(box);

		const layers = [];
		if (located.length > 1) {
			layers.push(
				L.polyline(
					located.map((s) => [s.lat, s.lng]),
					{ color: ROUTE_COLOR, weight: 3, opacity: 0.75, dashArray: "6 6" },
				),
			);
		}
		for (const s of data.stays) {
			const marker = L.circleMarker([s.lat, s.lng], {
				radius: 6,
				weight: 1.5,
				color: "#ffffff",
				fillColor: STAY_COLOR,
				fillOpacity: 1,
			}).bindTooltip(
				[
					`<strong>${escape(s.title)}</strong>`,
					escape(s.place),
					escape(s.offers.map((o) => __(o)).join(", ")),
					`<span class="mit-dcm__hint">${escape(__("{0} miles from the route · Click to open", [s.miles]))}</span>`,
				]
					.filter(Boolean)
					.join("<br>"),
				{ direction: "top", offset: [0, -6], className: "mit-dcm__tip" },
			);
			marker.on("click", () => openProfile({ id: s.church }));
			layers.push(marker);
		}
		for (const s of located) {
			const marker = L.marker([s.lat, s.lng], {
				icon: L.divIcon({
					className: "mit-dcm__stop",
					html: `<span>${s.index}</span>`,
					iconSize: [24, 24],
					iconAnchor: [12, 12],
				}),
				zIndexOffset: 1000,
			}).bindTooltip(
				[
					`<strong>${escape(s.index)}. ${escape(s.title)}</strong>`,
					escape(s.place),
					escape([s.date ? frappe.datetime.str_to_user(s.date) : "", s.purpose ? __(s.purpose) : ""].filter(Boolean).join(" · ")),
				]
					.filter(Boolean)
					.join("<br>"),
				{ direction: "top", offset: [0, -12], className: "mit-dcm__tip" },
			);
			marker.on("click", () => openProfile({ id: s.church }));
			layers.push(marker);
		}
		const group = L.featureGroup(layers).addTo(map);
		map.fitBounds(group.getBounds(), { padding: [28, 28], maxZoom: 11 });

		const missing = data.stops.length - located.length;
		legend.hidden = false;
		legend.innerHTML = [
			`<span class="mit-dcm__total">${escape(
				data.stops.length === 1 ? __("1 stop") : __("{0} stops", [data.stops.length]),
			)}${data.total_miles ? ` · ${escape(__("about {0} miles in a straight line", [Number(data.total_miles).toLocaleString()]))}` : ""}</span>`,
			data.stays_shown
				? `<span class="mit-dcm__key"><span class="mit-dcm__dot" style="background:${STAY_COLOR}"></span>${escape(
						data.stays.length === 1
							? __("1 place to stay near the route")
							: __("{0} places to stay near the route", [data.stays.length]),
				  )}</span>`
				: "",
			missing ? `<span class="text-muted">${escape(__("{0} without a map location", [missing]))}</span>` : "",
		].join("");
		say("");
		setTimeout(() => map.invalidateSize(), 0);
	}

	load();
	return {
		reload: load,
		destroy() {
			loadId++;
			resize?.disconnect();
			map?.remove();
			map = null;
		},
	};
}
