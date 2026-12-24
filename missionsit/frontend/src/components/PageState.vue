<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import Drawing from '@/components/Drawing.vue'
import Loading from '@/components/Loading.vue'

defineProps({ resource: { type: Object, required: true } })
</script>

<template>
  <Loading v-if="resource.loading && !resource.data" />
  <div v-else-if="resource.error" class="py-20 text-center">
    <Drawing name="cloud" />
    <p class="mt-5 text-ink">{{ __('This page could not load: {0}', [resource.error.messages?.[0] || resource.error.message]) }}</p>
    <button
      type="button"
      class="mt-4 rounded-full border border-ink/15 px-4 py-2 text-sm font-medium hover:border-airmail"
      @click="resource.reload()"
    >
      {{ __('Try again') }}
    </button>
  </div>
  <slot v-else-if="resource.data" :data="resource.data" />
</template>
