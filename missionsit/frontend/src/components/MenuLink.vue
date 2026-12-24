<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A link that an admin added: to a page of the web app, which opens in place, or to any other address.
import { appPath } from '@/utils'

defineProps({ link: { type: Object, required: true } })
</script>

<template>
  <RouterLink v-if="appPath(link)" :to="appPath(link)">
    <slot>{{ link.label }}</slot>
  </RouterLink>
  <a v-else :href="link.url" :target="link.new_tab ? '_blank' : undefined" :rel="link.new_tab ? 'noopener' : undefined">
    <slot>{{ link.label }}</slot>
  </a>
</template>
