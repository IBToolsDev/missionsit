<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// An icon of the desk's set, by the name a sidebar or a Home gives it.
import { computed } from 'vue'
import { iconSvg } from '@/icons'

const props = defineProps({ name: { type: String, default: '' }, size: { type: String, default: 'sm' } })
const svg = computed(() => iconSvg(props.name, props.size))
</script>

<template>
  <span class="inline-flex shrink-0" aria-hidden="true" v-html="svg" />
</template>
