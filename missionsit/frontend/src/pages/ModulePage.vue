<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// One desk module in the portal: its Home, or with ?type= in the address one of its lists.
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Drawing from '@/components/Drawing.vue'
import Loading from '@/components/Loading.vue'
import ModuleHome from '@/components/ModuleHome.vue'
import RecordList from '@/components/RecordList.vue'
import { portalModules } from '@/data'
import { usePageTitle } from '@/layouts/pageTitle'
import { findModule } from '@/portal'

const props = defineProps({ module: { type: String, required: true } })
const route = useRoute()
const router = useRouter()

const mod = computed(() => findModule(props.module))
const doctype = computed(() => route.query.type)
usePageTitle(() => mod.value?.doctypes.find((d) => d.doctype === doctype.value)?.label || mod.value?.title)
// Trips was a page for every member here once; it is on the website now.
watch(() => [portalModules.data, props.module], () => {
  if (portalModules.data && !mod.value && props.module === 'trips') router.replace('/trips')
}, { immediate: true })
</script>

<template>
  <div>
    <Loading v-if="portalModules.loading && !portalModules.data" />
    <div v-else-if="!mod" class="py-10">
      <Drawing name="passport" class="-ml-8 w-24" />
      <h1 class="heading t-h2 mt-6">{{ __('This part of the portal is not open to you') }}</h1>
      <p class="mt-2 text-ink-soft">{{ __('Your account does not have access to it. Ask the office if you think it should.') }}</p>
    </div>
    <RecordList v-else-if="doctype" :key="`${module}:${doctype}`" :module="mod" :doctype="doctype" />
    <ModuleHome v-else :key="module" :module="mod" />
  </div>
</template>
