<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A module's Home in the portal: the same Home as on the desk, drawn by the desk's own script from the same
// answer (see homeShell.js). Under it, the map that the desk page has there too.
import { defineAsyncComponent, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { readOnPull } from '@/data'
import { makeShell } from '@/homeShell'
import { OVERVIEW } from '@/portal'

// Each map brings Leaflet and its tiles with it, so it loads only on its own module.
const MAPS = {
  deputation: defineAsyncComponent(() => import('@/components/DeputationChurchMap.vue')),
  trips: defineAsyncComponent(() => import('@/components/TripsMap.vue')),
}
const METHOD = 'missionsit.api.portal.get_home'

const props = defineProps({ module: { type: Object, required: true } })
const isOverview = props.module.slug === OVERVIEW
const target = ref(null)
const shell = makeShell(props.module.slug, useRouter())
let home = null
let left = false

onMounted(async () => {
  const island = isOverview
    ? await import('../../../public/js/overview_home.island.js')
    : await import('../../../public/js/module_home.island.js')
  if (left) return
  home = island.mount(target.value, {
    method: METHOD,
    args: { module: props.module.slug },
    module: props.module.slug,
    title: props.module.title,
    shell,
    keepOnError: true,
  })
})
onBeforeUnmount(() => {
  left = true
  home?.app.unmount()
})
readOnPull({ reload: async () => home?.reload() })
</script>

<template>
  <div>
    <div ref="target" class="portal-home" :class="isOverview && 'mit-overview-home'" />
    <component :is="MAPS[module.slug]" v-if="MAPS[module.slug]" :module="module.slug" />
  </div>
</template>
