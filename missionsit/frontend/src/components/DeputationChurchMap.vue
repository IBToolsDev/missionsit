<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The deputation church map in the Member Portal: the Church Directory for missionaries seeking
// support. The pins come from get_church_map (see mit_deputation_church_map.py). Each drop-down is
// a layer of its own, and None leaves it off: Show pins churches as circles, My visits the reader's
// visits as diamonds, Accommodation the churches that offer one as triangles, and Resources the
// places of one resource list as squares. Several layers at once sit on top of each other, each in
// clusters of its own. The desk's map (public/js/deputation_church_map.island.js) uses the same
// shapes and colours. A church pin opens its profile, a resource its own record. Anyone the map
// is not for sees nothing of it, and a missionary still waiting on directory access is told why.
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { createResource } from 'frappe-ui'
import ChurchMap from '@/components/ChurchMap.vue'
import { useIsMobile } from '@/layouts/useIsMobile'
import { day, plural } from '@/utils'
import { __, lang } from '@/translation'

const props = defineProps({ module: { type: String, default: 'deputation' } })
const router = useRouter()
const isMobile = useIsMobile()

const NONE = 'None'
const VIEWS = ['All', 'Verified', 'Unverified', 'Active', NONE]
const VISITS = [NONE, 'All', 'Not Visited', 'Planned', 'Visited']
const ACCOMMODATIONS = [NONE, "Prophet's Chamber", 'RV Space', 'Room', 'Member Home', 'Other']
const RESOURCES = [NONE, 'Camping RV', 'Spring Water', 'Food Pantries', 'Laundromats', 'Rest Areas']

const SHOW_COLOR = '#2D4E9C'
const VISIT_STATES = {
  planned: { color: '#A8741C', label: __('Visit planned') },
  visited: { color: '#3E7A5C', label: __('Visited') },
  none: { color: '#6B7280', label: __('Not visited') },
}
const ACCOMMODATION_COLOR = '#1F7A8C'
const RESOURCE_COLORS = {
  'Camping RV': '#8A5A2B',
  'Spring Water': '#1D7FB8',
  'Food Pantries': '#7A4E9C',
  Laundromats: '#B0436E',
  'Rest Areas': '#5B6B2F',
}
const SHAPES = {
  circle: '<circle cx="7" cy="7" r="5.5"/>',
  diamond: '<polygon points="7,0.9 13.1,7 7,13.1 0.9,7"/>',
  triangle: '<polygon points="7,1.2 13.2,12.6 0.8,12.6"/>',
  square: '<rect x="1.75" y="1.75" width="10.5" height="10.5" rx="1.5"/>',
}
function shapeSvg(shape, color) {
  return `<svg viewBox="0 0 14 14" width="12" height="12" aria-hidden="true"><g fill="${color}" stroke="#fff" stroke-width="1.5" stroke-linejoin="round">${SHAPES[shape]}</g></svg>`
}

const view = ref('All')
const visits = ref(NONE)
const accommodation = ref(NONE)
const resource = ref(NONE)

const pins = createResource({
  url: '/api/method/missionsit.mit_deputation.doctype.mit_deputation_church_map.mit_deputation_church_map.get_church_map',
  method: 'GET',
})
function load() {
  pins.submit({ view: view.value, visits: visits.value, accommodation: accommodation.value, resources: resource.value })
}
watch([view, visits, accommodation, resource], load, { immediate: true })
// The map frames its pins once, when it first draws. After that a change of drop-down only
// redraws the layers where the reader is.
const keepView = ref(false)
watch([view, visits, accommodation, resource], () => (keepView.value = true))

const access = computed(() => pins.data?.access)
const found = computed(() => pins.data?.layers || {})
const layers = computed(() => [
  { key: 'show', shape: 'circle', color: () => SHOW_COLOR, pins: found.value.show },
  {
    key: 'visits',
    shape: 'diamond',
    color: (pin) => (VISIT_STATES[pin.visit_state] || VISIT_STATES.none).color,
    clusterColor: VISIT_STATES.visited.color,
    pins: found.value.visits,
  },
  { key: 'accommodation', shape: 'triangle', color: () => ACCOMMODATION_COLOR, pins: found.value.accommodation },
  {
    key: 'resources',
    shape: 'square',
    color: (pin) => RESOURCE_COLORS[pin.resource] || '#7A4E9C',
    pins: found.value.resources,
    frames: false,
  },
])
// The churches on any church layer, each counted once.
const churchCount = computed(
  () => new Set(['show', 'visits', 'accommodation'].flatMap((key) => (found.value[key] || []).map((c) => c.id))).size,
)
const anything = computed(() => layers.value.some((layer) => layer.pins?.length))

// One key for each layer that is on, in its shape, and one for each visit state it shows.
const legend = computed(() => {
  const entries = []
  const show = found.value.show || []
  if (show.length) entries.push({ key: 'show', svg: shapeSvg('circle', SHOW_COLOR), label: view.value === 'All' ? __('All churches') : __(view.value), count: show.length })
  const states = {}
  for (const pin of found.value.visits || []) states[pin.visit_state] = (states[pin.visit_state] || 0) + 1
  for (const [state, t] of Object.entries(VISIT_STATES)) {
    if (states[state]) entries.push({ key: `visit-${state}`, svg: shapeSvg('diamond', t.color), label: t.label, count: states[state] })
  }
  const offering = found.value.accommodation || []
  if (offering.length) entries.push({ key: 'accommodation', svg: shapeSvg('triangle', ACCOMMODATION_COLOR), label: __(accommodation.value), count: offering.length })
  const places = found.value.resources || []
  if (places.length) entries.push({ key: 'resources', svg: shapeSvg('square', RESOURCE_COLORS[resource.value] || '#7A4E9C'), label: __(resource.value), count: places.length })
  return entries
})

function escape(text) {
  const span = document.createElement('span')
  span.textContent = text ?? ''
  return span.innerHTML
}

function tooltip(c) {
  if (c.resource) return resourceTooltip(c)
  const lines = [`<strong>${escape(c.name)}</strong>`]
  if (c.pastor_name) lines.push(escape(__('Pastor {0}', [c.pastor_name])))
  const where = [c.city, c.state_province, c.country].filter(Boolean).join(', ')
  if (where) lines.push(escape(where))
  if (c.visit) {
    const what = c.visit.status === 'Planned' ? __('Visit planned {0}', [day(c.visit.date)]) : __('Last visit {0}', [day(c.visit.date)])
    lines.push(escape(c.visit.outcome ? `${what} · ${__(c.visit.outcome)}` : what))
  }
  if (c.accommodations?.length) lines.push(escape(c.accommodations.map((a) => __(a)).join(', ')))
  lines.push(`<span style="color:#6B7280;font-size:11px">${escape(c.last_verified ? __('Verified') : __('Not verified yet'))} · ${escape(__('Tap to open the profile'))}</span>`)
  return lines.join('<br>')
}

function resourceTooltip(r) {
  const lines = [`<strong>${escape(r.name)}</strong>`, escape(__(r.resource))]
  const where = [r.city, r.state_province, r.country].filter(Boolean).join(', ')
  if (where) lines.push(escape(where))
  lines.push(`<span style="color:#6B7280;font-size:11px">${escape(__('Tap to open it'))}</span>`)
  return lines.join('<br>')
}

function open(c) {
  if (!c.id) return
  const doctype = c.resource ? c.doctype : pins.data?.profile_doctype || 'Mit Directory Church'
  router.push({ name: 'Record', params: { module: props.module, doctype, name: c.id } })
}
</script>

<template>
  <section v-if="pins.error && !access" class="mt-6">
    <h2 class="heading t-h3">{{ __('Church map') }}</h2>
    <p class="mt-2 text-[#C33A3A]">{{ __('The church map could not load: {0}', [pins.error.messages?.[0] || pins.error.message]) }}</p>
  </section>
  <section v-else-if="access && access !== 'not_for_you'" class="mt-6" aria-labelledby="church-map-heading">
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h2 id="church-map-heading" class="heading t-h3">{{ __('Church map') }}</h2>
      <p v-if="access === 'ok'" class="text-sm text-ink-soft">
        {{ plural(churchCount, __('1 church'), __('{0} churches')) }}
      </p>
    </div>

    <p v-if="access === 'needs_access'" class="mt-2 max-w-2xl text-ink-soft">
      {{ pins.data.message }}
      <a href="/desk/mit-directory-access-request/new" class="font-semibold text-airmail hover:underline">{{ __('Ask for access') }}</a>
    </p>

    <template v-else>
      <div class="mt-3 flex flex-wrap gap-3 text-sm">
        <label class="flex items-center gap-2">
          <span class="text-ink-soft">{{ __('Show') }}</span>
          <select v-model="view" class="rounded-4 border border-ink/15 bg-transparent py-1.5 pl-2 pr-8 text-sm">
            <option v-for="v in VIEWS" :key="v" :value="v">{{ v === 'All' ? __('All churches') : __(v) }}</option>
          </select>
        </label>
        <label class="flex items-center gap-2">
          <span class="text-ink-soft">{{ __('My visits') }}</span>
          <select v-model="visits" class="rounded-4 border border-ink/15 bg-transparent py-1.5 pl-2 pr-8 text-sm">
            <option v-for="v in VISITS" :key="v" :value="v">{{ __(v) }}</option>
          </select>
        </label>
        <label class="flex items-center gap-2">
          <span class="text-ink-soft">{{ __('Accommodation') }}</span>
          <select v-model="accommodation" class="rounded-4 border border-ink/15 bg-transparent py-1.5 pl-2 pr-8 text-sm">
            <option v-for="a in ACCOMMODATIONS" :key="a" :value="a">{{ __(a) }}</option>
          </select>
        </label>
        <label class="flex items-center gap-2">
          <span class="text-ink-soft">{{ __('Resources') }}</span>
          <select v-model="resource" class="rounded-4 border border-ink/15 bg-transparent py-1.5 pl-2 pr-8 text-sm">
            <option v-for="r in RESOURCES" :key="r" :value="r">{{ __(r) }}</option>
          </select>
        </label>
      </div>

      <p v-if="pins.error" class="mt-3 text-[#C33A3A]">{{ pins.error.messages?.[0] || pins.error.message }}</p>
      <ChurchMap
        class="mt-3"
        :layers="layers"
        :keep-view="keepView"
        :tooltip="tooltip"
        :height="isMobile ? '22rem' : '30rem'"
        @select="open"
      />
      <ul v-if="legend.length" class="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm" :aria-label="__('Map key')">
        <li v-for="entry in legend" :key="entry.key" class="flex items-center gap-2">
          <span class="inline-flex" aria-hidden="true" v-html="entry.svg" />
          {{ entry.label }} <span class="tabular-nums text-ink-soft">{{ entry.count.toLocaleString(lang) }}</span>
        </li>
      </ul>
      <p v-if="!pins.loading && !anything" class="mt-2 text-ink-soft">{{ __('Nothing to pin: pick a layer, or another choice in one.') }}</p>
    </template>
  </section>
</template>
