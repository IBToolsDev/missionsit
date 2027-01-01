<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// Where /portal leads: to the Overview for a member who has one, to the list of modules for one with other
// work here, and to their own giving for everyone else.
import { watch } from 'vue'
import { useRouter } from 'vue-router'
import Loading from '@/components/Loading.vue'
import { portalModules } from '@/data'
import { MY_GIVING } from '@/layouts/navigation'
import { findModule, OVERVIEW } from '@/portal'

const router = useRouter()
watch(
  () => [portalModules.data, portalModules.error],
  ([modules, error]) => {
    if (!modules && !error) return
    router.replace(findModule(OVERVIEW) ? `/portal/${OVERVIEW}` : modules?.length ? '/portal/work' : MY_GIVING.route)
  },
  { immediate: true },
)
</script>

<template>
  <Loading />
</template>
