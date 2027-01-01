<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A module's stamp, in its own ink: the same one its Home carries (public/css/module_home.css).
import DeskIcon from '@/components/DeskIcon.vue'

defineProps({ module: { type: Object, required: true }, small: { type: Boolean, default: false } })
</script>

<template>
  <span class="mh-stamp module-ink" :class="[`mit-module-home--${module.slug}`, small && 'mh-stamp--small']" aria-hidden="true">
    <DeskIcon :name="module.icon" class="mh-stamp__face" />
  </span>
</template>
