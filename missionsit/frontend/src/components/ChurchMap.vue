<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// OpenStreetMap through Leaflet, with nearby churches gathered into clusters until you zoom in.
// Each pin shows only the church's name, unless the page gives a fuller tooltip. A church with a
// `tone` gets a pin in that colour (the deputation map colours churches by the reader's visits),
// and clicking a pin emits `select` with its church.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import L from '@/leaflet'
import 'leaflet.markercluster'
import 'leaflet.markercluster/dist/MarkerCluster.css'
import 'maplibre-gl/dist/maplibre-gl.css'
import '@maplibre/maplibre-gl-leaflet'
import { site } from '@/data'
import { plural } from '@/utils'

const props = defineProps({
  churches: { type: Array, default: () => [] },
  height: { type: String, default: '28rem' },
  interactive: { type: Boolean, default: true },
  // Plain dots instead of clusters: /missions/directory?clusters=off, for comparing the two.
  clustered: { type: Boolean, default: true },
  // A function from a church to its tooltip's HTML; by default the church's name as text.
  tooltip: { type: Function, default: null },
})
const emit = defineEmits(['select'])

const el = ref(null)
let map = null
let clusters = null
// Each church's marker, so the page can bring one into view (see focus below).
let markers = new Map()

// A small dot for one church, drawn in CSS so there are no marker images to serve.
const pins = new Map()
function pinFor(tone) {
  if (!pins.has(tone)) {
    const className = tone ? `church-pin church-pin--${tone}` : 'church-pin'
    pins.set(tone, L.divIcon({ className, iconSize: [12, 12], iconAnchor: [6, 6] }))
  }
  return pins.get(tone)
}
const TONE_COLORS = { planned: '#A8741C', visited: '#3E7A5C' }

function label(c) {
  if (props.tooltip) return props.tooltip(c)
  // Leaflet reads a string as HTML; a text node keeps a church's name as text.
  return document.createTextNode(c.name)
}

function clusterIcon(cluster) {
  const count = cluster.getChildCount()
  const size = count < 10 ? 30 : count < 100 ? 36 : count < 1000 ? 44 : 52
  const label = count >= 1000 ? `${(count / 1000).toFixed(count >= 10000 ? 0 : 1)}k` : String(count)
  return L.divIcon({
    html: `<span>${label}</span>`,
    className: 'church-cluster',
    iconSize: [size, size],
  })
}

function draw() {
  if (!map) return
  clusters?.remove()
  markers = new Map()
  if (!props.clustered) {
    // Every church as a dot on one canvas, which keeps seventeen thousand of them quick.
    const renderer = L.canvas({ padding: 0.5 })
    clusters = L.layerGroup(
      props.churches.map((c) => {
        const marker = L.circleMarker([c.lat, c.lng], {
          renderer,
          radius: 4,
          weight: 1,
          color: '#FFFFFF',
          fillColor: TONE_COLORS[c.tone] || '#2D4E9C',
          fillOpacity: 1,
        })
          .bindTooltip(label(c), { direction: 'top', offset: [0, -4] })
          .on('click', () => emit('select', c))
        markers.set(c, marker)
        return marker
      }),
    ).addTo(map)
    frame(L.latLngBounds(props.churches.map((c) => [c.lat, c.lng])))
    return
  }
  clusters = L.markerClusterGroup({
    chunkedLoading: true,
    showCoverageOnHover: false,
    spiderfyOnMaxZoom: true,
    maxClusterRadius: 50,
    iconCreateFunction: clusterIcon,
    // Our own click below: zooming to fit a cluster's churches can barely move the map when
    // they are spread far apart (across the date line, say), which looks like nothing happened.
    zoomToBoundsOnClick: false,
  })
  clusters.on('clusterclick', (event) => {
    const cluster = event.layer
    const max = map.getMaxZoom()
    if (map.getZoom() >= max) return cluster.spiderfy()
    // Two to five levels closer, centred on the cluster: closer when its churches fit, but
    // never one jump from the whole world to a single street.
    const zoom = map.getZoom()
    const fit = map.getBoundsZoom(cluster.getBounds(), false, L.point(48, 48))
    map.flyTo(cluster.getLatLng(), Math.min(max, zoom + 5, Math.max(zoom + 2, fit)), { duration: 0.6 })
  })
  clusters.addLayers(
    props.churches.map((c) => {
      const marker = L.marker([c.lat, c.lng], { icon: pinFor(c.tone), title: c.name, alt: c.name, keyboard: false })
        .bindTooltip(label(c), { direction: 'top', offset: [0, -6] })
        .on('click', () => emit('select', c))
      markers.set(c, marker)
      return marker
    }),
  )
  map.addLayer(clusters)
  frame(clusters.getBounds())
}

// Churches across the world: show the whole world; otherwise frame where they are.
function frame(bounds) {
  if (!props.churches.length || !bounds.isValid()) return
  if (bounds.getEast() - bounds.getWest() > 180) map.setView([24, 10], map.getMinZoom())
  else map.fitBounds(bounds, { padding: [24, 24], maxZoom: 9 })
}

// The base map is a MapLibre GL vector style drawn under Leaflet, so it stays sharp at every
// zoom. The style URL comes from the site (OpenFreeMap's Positron unless the site config names
// its own tile server). If WebGL is unavailable, fall back to OpenStreetMap's raster tiles.
const ATTRIBUTION =
  '&copy; <a href="https://openfreemap.org">OpenFreeMap</a> &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
let base = null
let baseStyle = null

// MapLibre draws with the graphics card. A browser without graphics acceleration draws WebGL on
// the CPU instead, and vector tiles are then slow enough to draw that the map seems to stop
// redrawing after a zoom. Ask the browser first: with failIfMajorPerformanceCaveat it gives no
// context when it would draw on the CPU, and the map uses raster tiles, which are light to draw.
// ?map=vector or ?map=raster in the address bar overrides this, for comparing the two.
const SOFTWARE_RENDERER = /swiftshader|llvmpipe|lavapipe|softpipe|software|basic render/i

function drawsFast() {
  const forced = new URLSearchParams(window.location.search).get('map')
  if (forced === 'vector') return true
  if (forced === 'raster') return false
  try {
    const canvas = document.createElement('canvas')
    const attrs = { failIfMajorPerformanceCaveat: true }
    const gl = canvas.getContext('webgl2', attrs) || canvas.getContext('webgl', attrs)
    if (!gl) return false
    // Not every browser counts a software renderer as a caveat, so check its name as well.
    const info = gl.getExtension('WEBGL_debug_renderer_info')
    const renderer = String(info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER))
    gl.getExtension('WEBGL_lose_context')?.loseContext()
    return !SOFTWARE_RENDERER.test(renderer)
  } catch {
    return false
  }
}

function rasterBase() {
  return L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    noWrap: true,
    bounds: WORLD,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  })
}

function setBase(style) {
  if (!map || !style || style === baseStyle) return
  base?.remove()
  baseStyle = style
  if (!drawsFast()) {
    base = rasterBase().addTo(map)
    return
  }
  try {
    base = L.maplibreGL({ style, attribution: ATTRIBUTION, interactive: false }).addTo(map)
  } catch {
    base = rasterBase().addTo(map)
  }
}

// One world, edge to edge: the map cannot be dragged past it, and at its furthest zoom the
// world exactly fills the box's width, so there are no grey bands and no repeated copies.
const WORLD = L.latLngBounds([-60, -180], [84, 180])

function fitWorldWidth() {
  if (!map) return
  const width = el.value.clientWidth || 256
  // Rounded up to the next quarter step, so the world always covers the full width.
  const zoom = Math.max(0, Math.ceil(Math.log2(width / 256) * 4) / 4)
  map.setMinZoom(zoom)
  if (map.getZoom() < zoom) map.setZoom(zoom)
}

let resize = null

onMounted(() => {
  map = L.map(el.value, {
    center: [24, 10],
    zoom: 2,
    zoomSnap: 0.25,
    // The cluster plugin needs a top zoom; vector tiles stay sharp well past street level.
    maxZoom: 18,
    maxBounds: WORLD.pad(0.05),
    maxBoundsViscosity: 1,
    // The Directory map zooms with the mouse wheel; the Home preview does not, so scrolling the
    // page past it is never caught by the map.
    scrollWheelZoom: props.interactive,
    wheelPxPerZoomLevel: 90,
    dragging: props.interactive,
    zoomControl: props.interactive,
    doubleClickZoom: props.interactive,
    attributionControl: true,
  })
  setBase(site.data?.map_style)
  fitWorldWidth()
  draw()
  resize = new ResizeObserver(() => {
    map.invalidateSize()
    fitWorldWidth()
  })
  resize.observe(el.value)
})
// Fly to one church and show its name: close enough to see the streets around it, and out of
// any cluster it would otherwise be folded into.
function focus(church) {
  const marker = markers.get(church)
  if (!map || !marker) return
  map.once('moveend', () => {
    if (clusters?.zoomToShowLayer) clusters.zoomToShowLayer(marker, () => marker.openTooltip())
    else marker.openTooltip()
  })
  map.flyTo([church.lat, church.lng], Math.max(map.getZoom(), 14), { duration: 0.8 })
}

// Fly to a place, such as where the visitor is, to see the churches around it.
function flyTo(lat, lng, zoom = 10) {
  map?.flyTo([lat, lng], zoom, { duration: 0.8 })
}

defineExpose({ focus, flyTo })

watch(() => props.churches, draw)
// The site settings may arrive after the map is drawn.
watch(() => site.data?.map_style, setBase)
onBeforeUnmount(() => {
  resize?.disconnect()
  if (!map) return
  // Leaflet ends a zoom animation on a timer that outlives map.remove(); leaving the page
  // mid-zoom (the Home preview zooms as it opens) would then throw. Mark the zoom as done first.
  map.stop()
  map._animatingZoom = false
  map.remove()
})
</script>

<template>
  <div
    ref="el"
    class="isolate z-0 w-full overflow-hidden rounded-7 border border-ink/10 bg-[#F2F3F0]"
    :style="{ height }"
    role="region"
    :aria-label="plural(churches.length, __('Map of 1 church'), __('Map of {0} churches'))"
  />
</template>

<style>
.church-pin {
  border: 2px solid #fff;
  border-radius: 50%;
  background: #2d4e9c;
  box-shadow: 0 1px 3px rgba(20, 33, 61, 0.35);
}

.church-pin--planned {
  background: #a8741c;
}

.church-pin--visited {
  background: #3e7a5c;
}

/* Clusters: airmail blue with a soft halo, the count in white. */
.church-cluster {
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: rgba(45, 78, 156, 0.25);
}

.church-cluster span {
  display: grid;
  place-items: center;
  width: calc(100% - 8px);
  height: calc(100% - 8px);
  border-radius: 50%;
  background: #2d4e9c;
  color: #fff;
  font: 600 12px/1 Inter, system-ui, sans-serif;
  font-variant-numeric: tabular-nums;
}
</style>
