<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// One praise report on the Prayer Wall: what God has done, told by the missionary, when it
// answers no request on the wall.
import { computed, ref } from 'vue'
import { Avatar } from 'frappe-ui'
import { day } from '@/utils'
import { __ } from '@/translation'

const props = defineProps({
  praise: { type: Object, required: true },
})

const LONG = 240
const open = ref(false)
const who = computed(() => props.praise.from || {})
const long = computed(() => (props.praise.story || '').length > LONG)
</script>

<template>
  <article class="flex flex-col rounded-6 border border-sage/25 bg-sage-tint/60 p-5">
    <div class="flex items-center justify-between gap-3">
      <span class="text-xs font-semibold uppercase tracking-[0.08em] text-sage">{{ __(praise.category || 'Praise') }}</span>
      <span class="inline-flex items-center gap-1 rounded-full bg-sage px-2.5 py-0.5 text-xs font-semibold text-white">
        <span class="lucide-party-popper size-3.5" aria-hidden="true" />{{ __('Praise') }}
      </span>
    </div>

    <h3 class="heading t-h4 mt-2">{{ praise.title }}</h3>
    <p v-if="praise.story" class="mt-2 whitespace-pre-line text-[15px] leading-7 text-ink-soft" :class="{ 'line-clamp-5': long && !open }">
      {{ praise.story }}
    </p>
    <button v-if="long" type="button" class="mt-1 self-start text-sm font-semibold text-sage hover:underline" :aria-expanded="open" @click="open = !open">
      {{ open ? __('Show less') : __('Read more') }}
    </button>

    <div class="mt-auto flex min-w-0 items-center gap-2.5 pt-5 text-sm">
      <img v-if="who.image" :src="who.image" alt="" class="size-8 shrink-0 rounded-full object-cover" />
      <Avatar v-else :label="who.name || __('One of our missionaries')" size="md" class="shrink-0" />
      <span class="min-w-0 leading-5">
        <RouterLink
          v-if="who.slug"
          :to="`/missionaries/${encodeURIComponent(who.slug)}`"
          class="block truncate font-semibold text-ink hover:text-sage"
        >
          {{ who.name }}
        </RouterLink>
        <span v-else class="block truncate font-semibold text-ink">{{ who.name || __('One of our missionaries') }}</span>
        <span class="block text-ink-soft">{{ __('Praise on {0}', [day(praise.date)]) }}</span>
      </span>
    </div>
  </article>
</template>
