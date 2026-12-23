<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// One request on the Prayer Wall: what to pray for, who asked, and an "I prayed" button that
// counts each visitor once, with how many prayed this week. An answered request shows how many
// prayed instead of the button, and the story of the answer when the missionary shared one.
import { computed, ref } from 'vue'
import { Avatar } from 'frappe-ui'
import { prayed, prayFor } from '@/prayed'
import { ago, day, plural } from '@/utils'
import { __ } from '@/translation'

const props = defineProps({
  request: { type: Object, required: true },
  // Leave out who asked, on a missionary's own profile.
  showWho: { type: Boolean, default: true },
})

const LONG = 240
const open = ref(false)
const error = ref('')
const justPrayed = ref(false)
const done = computed(() => prayed.has(props.request.name))
const who = computed(() => props.request.from || {})
const long = computed(() => (props.request.text || '').length > LONG)

async function pray() {
  error.value = ''
  justPrayed.value = true
  try {
    await prayFor(props.request)
  } catch {
    error.value = __('That did not go through. Try again.')
  }
}
</script>

<template>
  <article
    class="flex flex-col rounded-6 border p-5"
    :class="request.answered ? 'border-sage/25 bg-sage-tint/60' : 'border-ink/10 bg-white'"
  >
    <div class="flex items-center justify-between gap-3">
      <span class="text-xs font-semibold uppercase tracking-[0.08em]" :class="request.answered ? 'text-sage' : 'text-airmail'">
        {{ __(request.category || 'Prayer') }}
      </span>
      <span v-if="request.answered" class="inline-flex items-center gap-1 rounded-full bg-sage px-2.5 py-0.5 text-xs font-semibold text-white">
        <span class="lucide-check size-3.5" aria-hidden="true" />{{ __('Answered') }}
      </span>
    </div>

    <h3 class="heading t-h4 mt-2">{{ request.title }}</h3>
    <p v-if="request.text" class="mt-2 whitespace-pre-line text-[15px] leading-7 text-ink-soft" :class="{ 'line-clamp-5': long && !open }">
      {{ request.text }}
    </p>
    <button v-if="long" type="button" class="mt-1 self-start text-sm font-semibold text-airmail hover:underline" :aria-expanded="open" @click="open = !open">
      {{ open ? __('Show less') : __('Read more') }}
    </button>
    <div v-if="request.answered && request.praise" class="mt-3 rounded-4 bg-white/70 p-3">
      <p class="text-xs font-semibold uppercase tracking-[0.08em] text-sage">{{ __('How God answered') }}</p>
      <p class="mt-1 whitespace-pre-line text-[15px] leading-7 text-ink">{{ request.praise }}</p>
    </div>

    <div class="mt-auto flex flex-wrap items-end justify-between gap-x-4 gap-y-3 pt-5">
      <div class="flex min-w-0 items-center gap-2.5 text-sm">
        <template v-if="showWho">
          <template v-if="who.kind === 'missionary'">
            <img v-if="who.image" :src="who.image" alt="" class="size-8 shrink-0 rounded-full object-cover" />
            <Avatar v-else :label="who.name" size="md" class="shrink-0" />
          </template>
          <span v-else class="grid size-8 shrink-0 place-items-center rounded-full bg-mist text-ink-soft" aria-hidden="true">
            <span class="lucide-hand-heart size-4" />
          </span>
        </template>
        <span class="min-w-0 leading-5">
          <template v-if="showWho">
            <RouterLink
              v-if="who.kind === 'missionary' && who.slug"
              :to="`/missionaries/${encodeURIComponent(who.slug)}`"
              class="block truncate font-semibold text-ink hover:text-airmail"
            >
              {{ who.name }}
            </RouterLink>
            <span v-else class="block truncate font-semibold text-ink">
              {{ who.name || (who.kind === 'missionary' ? __('One of our missionaries') : __('Someone visiting')) }}
            </span>
          </template>
          <span class="block text-ink-soft">
            <template v-if="request.answered && request.date_answered">{{ __('Answered {0}', [day(request.date_answered)]) }}</template>
            <template v-else>{{ __('Asked {0}', [ago(request.date_requested)]) }}</template>
          </span>
        </span>
      </div>

      <p v-if="request.answered" class="text-sm font-medium text-sage">
        {{ request.prayed ? plural(request.prayed, __('1 person prayed'), __('{0} people prayed')) : '' }}
      </p>
      <button
        v-else
        type="button"
        class="inline-flex shrink-0 items-center gap-2 rounded-full border px-3.5 py-1.5 text-sm font-semibold transition-colors"
        :class="done ? 'border-airmail bg-airmail text-white' : 'border-ink/15 text-ink hover:border-airmail hover:text-airmail'"
        :aria-pressed="done"
        :aria-label="done ? __('You prayed for this. {0} prayed in all.', [request.prayed]) : __('I prayed for this. {0} prayed so far.', [request.prayed])"
        @click="pray"
      >
        <span class="lucide-hand-heart size-4" :class="{ pop: done && justPrayed }" aria-hidden="true" />
        {{ done ? __('You prayed') : __('I prayed') }}
        <span class="tabular-nums" :class="done ? 'text-white/80' : 'text-ink-soft'" aria-hidden="true">{{ request.prayed }}</span>
      </button>
    </div>
    <p v-if="!request.answered && request.prayed_week" class="mt-2 text-xs text-ink-soft">
      {{ plural(request.prayed_week, __('1 prayer this week'), __('{0} prayers this week')) }}
    </p>
    <p v-if="error" class="mt-2 text-sm text-[#C33A3A]" role="alert">{{ error }}</p>
  </article>
</template>
