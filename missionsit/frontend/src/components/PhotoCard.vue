<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A story or a gallery as a card: its photo, its title, a line of text and the way to its page.
import { day } from '@/utils'

defineProps({
  to: { type: String, required: true },
  title: { type: String, required: true },
  image: { type: String, default: '' },
  text: { type: String, default: '' },
  date: { type: String, default: '' },
})
</script>

<template>
  <RouterLink :to="to" class="group block overflow-hidden rounded-6 border border-ink/10 bg-white hover:border-airmail">
    <img v-if="image" :src="image" alt="" class="aspect-[3/2] w-full object-cover" loading="lazy" />
    <div class="p-5">
      <h3 class="heading t-h4 group-hover:text-airmail">{{ title }}</h3>
      <p v-if="text" class="mt-1 line-clamp-3 text-[15px] leading-7 text-ink-soft">{{ text }}</p>
      <p v-if="date" class="mt-1 text-sm text-ink-soft">{{ day(date) }}</p>
    </div>
  </RouterLink>
</template>
