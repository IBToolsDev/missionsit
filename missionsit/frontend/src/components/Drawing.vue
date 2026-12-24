<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// One of the small line drawings in public/drawings, which the trip pages in www/ share. It says at a
// glance what an empty page is for: at most one on a page, and never the only way to say something.
const FOLDER = '../../../public/drawings'
const files = import.meta.glob('../../../public/drawings/*.svg', { query: '?raw', import: 'default', eager: true })

defineProps({ name: { type: String, required: true } })
</script>

<template>
  <span class="block" aria-hidden="true" v-html="files[`${FOLDER}/${name}.svg`]" />
</template>
