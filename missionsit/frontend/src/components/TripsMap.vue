<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The trips map under the Trips Home, as on the desk: each coming trip the member may see, pinned in the
// colour of its status. A pin opens its trip. Nothing shows until a trip has a place on the map.
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { createResource } from 'frappe-ui'
import ChurchMap from '@/components/ChurchMap.vue'
import { readOnPull } from '@/data'
import { useIsMobile } from '@/layouts/useIsMobile'
import { day } from '@/utils'
import { __ } from '@/translation'

const props = defineProps({ module: { type: String, default: 'trips' } })
const router = useRouter()
const isMobile = useIsMobile()

// The desk map's colours (public/js/trips_map.island.js).
const TONES = { Planning: '#6B7280', Open: '#2D4E9C', Full: '#A8741C', Completed: '#3E7A5C' }

const found = createResource({
  url: '/api/method/missionsit.mit_trips.doctype.mit_trips_map.mit_trips_map.get_trip_map',
  method: 'GET',
  auto: true,
})
readOnPull(found)
const trips = computed(() => (found.data?.trips || []).map((trip) => ({ ...trip, name: trip.title })))
const layers = computed(() => [
  { key: 'trips', shape: 'circle', color: (trip) => TONES[trip.status] || TONES.Planning, pins: trips.value },
])
const legend = computed(() => Object.keys(TONES).filter((status) => trips.value.some((trip) => trip.status === status)))

function escape(text) {
  const span = document.createElement('span')
  span.textContent = text ?? ''
  return span.innerHTML
}
function tooltip(trip) {
  const dates = trip.start_date && trip.end_date ? __('{0} to {1}', [day(trip.start_date), day(trip.end_date)]) : day(trip.start_date || trip.end_date)
  const about = [trip.destination, dates, __(trip.status), trip.missionary].filter(Boolean).join(' · ')
  return `<strong>${escape(trip.title)}</strong><br>${escape(about)}`
}
const open = (trip) => router.push(`/portal/${props.module}/${encodeURIComponent(found.data.trip_doctype)}/${encodeURIComponent(trip.id)}`)
</script>

<template>
  <section v-if="trips.length" class="mt-2" aria-labelledby="trips-map">
    <h2 id="trips-map" class="heading text-[20px]">{{ __('Trips map') }}</h2>
    <ChurchMap class="mt-3" :layers="layers" :tooltip="tooltip" :height="isMobile ? '20rem' : '26rem'" @select="open" />
    <ul class="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm" :aria-label="__('Map key')">
      <li v-for="status in legend" :key="status" class="flex items-center gap-2">
        <span class="size-2.5 rounded-full" :style="{ background: TONES[status] }" aria-hidden="true" />{{ __(status) }}
      </li>
    </ul>
  </section>
</template>
