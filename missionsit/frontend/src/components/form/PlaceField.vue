<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A place on the map: tap where it is, or use where you are now. Saved as the desk's map field saves it.
import { computed, ref } from 'vue'
import ChurchMap from '@/components/ChurchMap.vue'
import { __ } from '@/translation'

const props = defineProps({ value: { type: [String, Object], default: null }, readOnly: { type: Boolean, default: false } })
const emit = defineEmits(['change'])

const points = computed(() => {
  try {
    const { features = [] } = typeof props.value === 'string' ? JSON.parse(props.value) : props.value || {}
    return features
      .filter((feature) => feature?.geometry?.type === 'Point')
      .map(({ geometry }) => ({ lat: geometry.coordinates[1], lng: geometry.coordinates[0], name: `${geometry.coordinates[1].toFixed(4)}, ${geometry.coordinates[0].toFixed(4)}` }))
  } catch {
    return []
  }
})
// The map frames the place it opens with; after that it stays where the member has moved it.
const isPicking = ref(false)
const problem = ref('')
function pick({ lat, lng }) {
  if (props.readOnly) return
  isPicking.value = true
  problem.value = ''
  const coordinates = [Number(lng.toFixed(6)), Number(lat.toFixed(6))]
  emit('change', JSON.stringify({ type: 'FeatureCollection', features: [{ type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates } }] }))
}
const map = ref(null)
function here() {
  problem.value = ''
  navigator.geolocation?.getCurrentPosition(
    ({ coords }) => {
      pick({ lat: coords.latitude, lng: coords.longitude })
      map.value?.flyTo(coords.latitude, coords.longitude, 14)
    },
    () => (problem.value = __('Your browser did not give where you are. Tap the map instead.')),
  )
}
</script>

<template>
  <div>
    <ChurchMap ref="map" :churches="points" :clustered="false" :keep-view="isPicking" :class="!readOnly && 'pick-place'" height="18rem" @pick="pick" />
    <div v-if="!readOnly" class="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
      <span class="text-ink-soft">{{ points.length ? points[0].name : __('Tap the map to set the place.') }}</span>
      <button type="button" class="font-medium text-airmail hover:underline" @click="here">{{ __('Use where I am now') }}</button>
      <button v-if="points.length" type="button" class="font-medium text-ink-soft hover:text-[#B3261E]" @click="emit('change', null)">{{ __('Clear') }}</button>
    </div>
    <p v-if="problem" class="mt-1 text-sm text-[#B3261E]" role="alert">{{ problem }}</p>
  </div>
</template>
