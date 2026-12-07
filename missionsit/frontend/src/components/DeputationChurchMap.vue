<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The deputation church map in the Member Portal: the Church Directory for missionaries seeking
// support, each pin coloured by the reader's own visits. The pins come from get_church_map (see
// mit_deputation_church_map.py); clicking one opens that church's profile. Anyone the map is not
// for sees nothing of it, and a missionary still waiting on directory access is told why.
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

const VIEWS = ['All', 'Verified', 'Unverified', 'Active']
const VISITS = ['All', 'Not Visited', 'Planned', 'Visited']
const ACCOMMODATIONS = ["Prophet's Chamber", 'RV Space', 'Room', 'Member Home', 'Other']
const TONES = [
  { key: 'none', label: __('Not visited'), color: '#2D4E9C' },
  { key: 'planned', label: __('Visit planned'), color: '#A8741C' },
  { key: 'visited', label: __('Visited'), color: '#3E7A5C' },
]

const view = ref('All')
const visits = ref('All')
const accommodation = ref('')

const pins = createResource({
  url: '/api/method/missionsit.mit_deputation.doctype.mit_deputation_church_map.mit_deputation_church_map.get_church_map',
  method: 'GET',
})
function load() {
  // A GET sends every parameter as text, so an unset one would arrive as "undefined": leave it out.
  const params = { view: view.value, visits: visits.value }
  if (accommodation.value) params.accommodation = accommodation.value
  pins.submit(params)
}
watch([view, visits, accommodation], load, { immediate: true })

const access = computed(() => pins.data?.access)
const churches = computed(() =>
  (pins.data?.churches || []).map((c) => ({ ...c, tone: c.visit_state === 'none' ? null : c.visit_state })),
)
const counts = computed(() => {
  const found = { none: 0, planned: 0, visited: 0 }
  for (const c of churches.value) found[c.visit_state] = (found[c.visit_state] || 0) + 1
  return found
})

function escape(text) {
  const span = document.createElement('span')
  span.textContent = text ?? ''
  return span.innerHTML
}

function tooltip(c) {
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

function open(c) {
  if (!c.id) return
  const doctype = pins.data?.profile_doctype || 'Mit Directory Church'
  router.push(`/portal/${props.module}/${encodeURIComponent(doctype)}/${encodeURIComponent(c.id)}`)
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
        {{ plural(churches.length, __('1 church'), __('{0} churches')) }}
      </p>
    </div>

    <p v-if="access === 'needs_access'" class="mt-2 max-w-2xl text-ink-soft">
      {{ pins.data.message }}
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
            <option value="">{{ __('Any') }}</option>
            <option v-for="a in ACCOMMODATIONS" :key="a" :value="a">{{ __(a) }}</option>
          </select>
        </label>
      </div>

      <p v-if="pins.error" class="mt-3 text-[#C33A3A]">{{ pins.error.messages?.[0] || pins.error.message }}</p>
      <ChurchMap
        class="mt-3"
        :churches="churches"
        :tooltip="tooltip"
        :height="isMobile ? '22rem' : '30rem'"
        @select="open"
      />
      <ul class="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm" :aria-label="__('Map key')">
        <li v-for="t in TONES" :key="t.key" class="flex items-center gap-2">
          <span class="size-2.5 rounded-full ring-2 ring-white" :style="{ background: t.color }" aria-hidden="true" />
          {{ t.label }} <span class="tabular-nums text-ink-soft">{{ counts[t.key].toLocaleString(lang) }}</span>
        </li>
      </ul>
      <p v-if="!pins.loading && !churches.length" class="mt-2 text-ink-soft">{{ __('No church with a map location matches these filters.') }}</p>
    </template>
  </section>
</template>
