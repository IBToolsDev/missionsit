<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The missionary that a page is about, with the way to their profile.
import { Avatar } from 'frappe-ui'

defineProps({ profile: { type: Object, required: true } })
</script>

<template>
  <RouterLink :to="`/missionaries/${encodeURIComponent(profile.slug)}`" class="inline-flex items-center gap-2.5 text-sm font-semibold text-ink hover:text-airmail">
    <img v-if="profile.image" :src="profile.image" alt="" class="size-8 shrink-0 rounded-full object-cover" />
    <Avatar v-else :label="profile.display_name" size="md" class="shrink-0" />
    {{ profile.display_name }}
  </RouterLink>
</template>
