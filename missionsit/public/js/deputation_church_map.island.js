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

// Each drop-down on the map is a layer with a shape of its own, drawn in this order so a later
// layer sits on top: Show as circles, My Visits as diamonds, Accommodation as triangles and
// Resources as squares. The portal's map (frontend/src/components/DeputationChurchMap.vue) uses
// the same shapes and colours.
const SHOW_COLOR = "#2d4e9c";
const VISIT_STATES = {
	planned: { color: "#a8741c", label: __("Visit planned") },
	visited: { color: "#3e7a5c", label: __("Visited") },
	none: { color: "#6b7280", label: __("Not visited") },
};
const ACCOMMODATION_COLOR = "#1f7a8c";
const RESOURCE_COLORS = {
	"Camping RV": "#8a5a2b",
	"Spring Water": "#1d7fb8",
	"Food Pantries": "#7a4e9c",
	Laundromats: "#b0436e",
	"Rest Areas": "#5b6b2f",
};
const LAYERS = [
	{ key: "show", shape: "circle", color: () => SHOW_COLOR },
	{ key: "visits", shape: "diamond", color: (pin) => (VISIT_STATES[pin.visit_state] || VISIT_STATES.none).color },
	{ key: "accommodation", shape: "triangle", color: () => ACCOMMODATION_COLOR },
	{ key: "resources", shape: "square", color: (pin) => RESOURCE_COLORS[pin.resource] || "#7a4e9c" },
];
const SHAPES = {
	circle: '<circle cx="7" cy="7" r="5.5"/>',
	diamond: '<polygon points="7,0.9 13.1,7 7,13.1 0.9,7"/>',
	triangle: '<polygon points="7,1.2 13.2,12.6 0.8,12.6"/>',
	square: '<rect x="1.75" y="1.75" width="10.5" height="10.5" rx="1.5"/>',
};

// A pin's shape in its colour, outlined in white so it shows on any map.
function shapeSvg(shape, color, size = 14) {
	return `<svg viewBox="0 0 14 14" width="${size}" height="${size}" aria-hidden="true"><g fill="${color}" stroke="#fff" stroke-width="1.5" stroke-linejoin="round">${SHAPES[shape]}</g></svg>`;
}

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
.mit-dcm__pin { filter: drop-shadow(0 1px 1.5px rgba(20, 33, 61, 0.45)); cursor: pointer; }
.mit-dcm__pin svg, .mit-dcm__shape svg { display: block; }
.mit-dcm__shape { display: inline-flex; }
.mit-dcm__stop { display: grid; place-items: center; border-radius: 50%; background: #2d4e9c; border: 2px solid #fff; box-shadow: 0 1px 4px rgba(20, 33, 61, 0.4); cursor: pointer; }
.mit-dcm__stop span { color: #fff; font: 700 11px/1 var(--font-stack, system-ui, sans-serif); }
.mit-dcm__cluster { display: grid; place-items: center; border-radius: 50%; }
.mit-dcm__cluster--square, .mit-dcm__cluster--square span { border-radius: 6px; }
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

function resourceTooltip(r) {
	const lines = [`<strong>${escape(r.name)}</strong>`, escape(__(r.resource))];
	if (place(r)) lines.push(escape(place(r)));
	lines.push(`<span class="mit-dcm__hint">${escape(__("Click to open it"))}</span>`);
	return lines.join("<br>");
}

function openResource(r, newTab) {
	if (newTab) window.open(frappe.utils.get_form_link(r.doctype, r.id), "_blank");
	else frappe.set_route("Form", r.doctype, r.id);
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
 * options.filters   { view, visits, accommodation, resources } as the form's fields name them;
 *                   each is a layer, and None leaves it off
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
	// The drawn layers, by key, each in its own clusters.
	let drawn = {};
	let resize = null;
	let filters = { view: "All", ...(options.filters || {}) };
	let loadId = 0;
	// The map frames its pins once, when it first draws. After that a change of drop-down only
	// redraws the layers where the reader is.
	let framed = false;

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

	// A cluster in its layer's colour, with how many pins it holds.
	function clusterIcon(cluster, color, shape) {
		const count = cluster.getChildCount();
		const size = count < 10 ? 30 : count < 100 ? 36 : count < 1000 ? 44 : 52;
		const label = count >= 1000 ? `${(count / 1000).toFixed(count >= 10000 ? 0 : 1)}k` : String(count);
		return L.divIcon({
			html: `<span style="background:${color};box-shadow:0 0 0 4px ${color}40">${label}</span>`,
			className: `mit-dcm__cluster mit-dcm__cluster--${shape}`,
			iconSize: [size, size],
		});
	}

	const icons = {};
	function iconFor(shape, color) {
		const key = `${shape} ${color}`;
		icons[key] ||= L.divIcon({
			className: "mit-dcm__pin",
			html: shapeSvg(shape, color),
			iconSize: [14, 14],
			iconAnchor: [7, 7],
		});
		return icons[key];
	}

	// What a click on a pin opens: a church's profile, or a resource's own record.
	function whenClicked(marker, pin, isResource) {
		marker.on("click", (event) => {
			const e = event.originalEvent || {};
			(isResource ? openResource : openProfile)(pin, e.metaKey || e.ctrlKey);
		});
		return marker;
	}

	// One layer's pins in clusters of its own colour, so layers never merge into each other. A
	// click on a cluster flies in two to five levels, centred on it, so a cluster spread far apart
	// still visibly opens up.
	function clustered(spec, pins, color) {
		const group = L.markerClusterGroup({
			chunkedLoading: true,
			showCoverageOnHover: false,
			spiderfyOnMaxZoom: true,
			maxClusterRadius: 50,
			iconCreateFunction: (cluster) => clusterIcon(cluster, color, spec.shape),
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
		group.addLayers(pins.map((pin) => markerFor(spec, pin)));
		return group;
	}

	function markerFor(spec, pin) {
		const isResource = spec.key === "resources";
		const marker = L.marker([pin.lat, pin.lng], {
			icon: iconFor(spec.shape, spec.color(pin)),
			alt: pin.name,
			keyboard: false,
		}).bindTooltip(isResource ? resourceTooltip(pin) : tooltip(pin), {
			direction: "top",
			offset: [0, -6],
			className: "mit-dcm__tip",
		});
		return whenClicked(marker, pin, isResource);
	}

	// Without the cluster plugin: one layer's pins as dots on one canvas, which stays quick.
	function dots(spec, pins) {
		const renderer = L.canvas({ padding: 0.5, tolerance: 4 });
		return L.featureGroup(
			pins.map((pin) =>
				whenClicked(
					L.circleMarker([pin.lat, pin.lng], {
						renderer,
						radius: 5,
						weight: 1.5,
						color: "#ffffff",
						fillColor: spec.color(pin),
						fillOpacity: 1,
					}).bindTooltip(spec.key === "resources" ? resourceTooltip(pin) : tooltip(pin), {
						direction: "top",
						offset: [0, -6],
						className: "mit-dcm__tip",
					}),
					pin,
					spec.key === "resources",
				),
			),
		);
	}

	function drawLayer(spec, pins) {
		const color = spec.key === "resources" ? RESOURCE_COLORS[filters.resources] || "#7a4e9c" : spec.key === "visits" ? VISIT_STATES.visited.color : spec.color();
		if (L.markerClusterGroup) {
			try {
				return clustered(spec, pins, color).addTo(map);
			} catch (err) {
				// An older Leaflet than the cluster plugin expects: draw plain dots instead.
				console.warn("Church map: clustering failed, drawing dots", err);
			}
		}
		return dots(spec, pins).addTo(map);
	}

	// keepView leaves the map where it is, as after any change of drop-down: the pins it adds stay
	// in their clusters until one is clicked. Only the church layers frame the view.
	function draw(layers, keepView = false) {
		Object.values(drawn).forEach((group) => group.remove());
		drawn = {};
		for (const spec of LAYERS) {
			const pins = layers[spec.key] || [];
			if (pins.length) drawn[spec.key] = drawLayer(spec, pins);
		}
		if (keepView) return;
		const bounds = L.latLngBounds([]);
		for (const key of ["show", "visits", "accommodation"]) if (drawn[key]) bounds.extend(drawn[key].getBounds());
		if (!bounds.isValid()) map.setView([24, 10], 2);
		else if (bounds.getEast() - bounds.getWest() > 180) map.setView([24, 10], 2);
		else map.fitBounds(bounds, { padding: [24, 24], maxZoom: 11 });
	}

	function key(shape, color, label, count) {
		return `<span class="mit-dcm__key"><span class="mit-dcm__shape">${shapeSvg(shape, color, 12)}</span>${escape(label)} <span class="text-muted">${count.toLocaleString()}</span></span>`;
	}

	// One entry for each layer that is on, in its shape, and one for each visit state it shows.
	function drawLegend(layers) {
		const entries = [];
		if (layers.show?.length) {
			entries.push(key("circle", SHOW_COLOR, filters.view === "All" ? __("All churches") : __(filters.view), layers.show.length));
		}
		const states = {};
		for (const pin of layers.visits || []) states[pin.visit_state] = (states[pin.visit_state] || 0) + 1;
		for (const [state, t] of Object.entries(VISIT_STATES)) if (states[state]) entries.push(key("diamond", t.color, t.label, states[state]));
		if (layers.accommodation?.length) {
			entries.push(key("triangle", ACCOMMODATION_COLOR, __(filters.accommodation), layers.accommodation.length));
		}
		if (layers.resources?.length) {
			entries.push(key("square", RESOURCE_COLORS[filters.resources] || "#7a4e9c", __(filters.resources), layers.resources.length));
		}
		legend.hidden = !entries.length;
		legend.innerHTML = entries.join("");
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
			if (data.access === "needs_access") {
				status.insertAdjacentHTML(
					"beforeend",
					` <a href="/desk/mit-directory-access-request/new">${escape(__("Ask for access"))}</a>`,
				);
			}
			return;
		}
		el.hidden = false;
		try {
			ensureMap();
			draw(data.layers, framed);
			framed = true;
		} catch (err) {
			console.error("Church map", err);
			say(__("The church map could not draw: {0}", [err.message || err]));
			return;
		}
		drawLegend(data.layers);
		say(Object.values(data.layers).some((pins) => pins.length) ? "" : __("Nothing to pin: pick a layer, or another choice in one."));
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
