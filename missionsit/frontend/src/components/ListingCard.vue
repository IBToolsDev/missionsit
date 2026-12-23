<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// One free resource on the Marketplace. How to reach the person offering it shows only when the
// server sent it, which it does for signed-in missionaries, churches, agencies
// and admins.
import { computed, ref } from 'vue'
import { typeIcon } from '@/marketplace'

const props = defineProps({
  listing: { type: Object, required: true },
  // A shorter card for the home page: no contact block, a shorter description.
  compact: { type: Boolean, default: false },
})

const open = ref(false)
const long = computed(() => (props.listing.description || '').length > (props.compact ? 140 : 220))
const contact = computed(() => props.listing.contact)
const hasContact = computed(() => contact.value && (contact.value.email || contact.value.phone || contact.value.website))
const site = (url) => String(url || '').replace(/^https?:\/\//, '').replace(/\/$/, '')
</script>

<template>
  <article class="flex flex-col rounded-6 border border-ink/10 bg-white p-5">
    <div class="flex items-center gap-2.5">
      <span class="grid size-9 shrink-0 place-items-center rounded-full bg-harvest-tint text-harvest-dark" aria-hidden="true">
        <span :class="typeIcon(listing.type)" class="size-[18px]" />
      </span>
      <span class="min-w-0 truncate text-xs font-semibold uppercase tracking-[0.08em] text-harvest-dark">{{ __(listing.type) }}</span>
      <span class="ml-auto shrink-0 rounded-full bg-sage-tint px-2.5 py-0.5 text-xs font-semibold text-sage">{{ __('Free') }}</span>
    </div>

    <h3 class="heading t-h4 mt-4">{{ listing.title }}</h3>
    <p v-if="listing.offered_by" class="mt-0.5 text-sm text-ink-soft">{{ __('Offered by {0}', [listing.offered_by]) }}</p>
    <p v-if="listing.place" class="mt-1 flex items-start gap-1 text-sm text-ink-soft">
      <span class="lucide-map-pin mt-[3px] size-3.5 shrink-0" aria-hidden="true" />{{ listing.place }}
    </p>
    <p v-if="listing.description" class="mt-3 whitespace-pre-line text-[15px] leading-7 text-ink-soft" :class="{ 'line-clamp-3': compact, 'line-clamp-5': !compact && long && !open }">
      {{ listing.description }}
    </p>
    <button v-if="long && !compact" type="button" class="mt-1 self-start text-sm font-semibold text-airmail hover:underline" :aria-expanded="open" @click="open = !open">
      {{ open ? __('Show less') : __('Read more') }}
    </button>
    <p v-if="listing.schedule && !compact" class="mt-3 flex items-start gap-1.5 text-sm text-ink">
      <span class="lucide-calendar mt-0.5 size-4 shrink-0 text-ink-soft" aria-hidden="true" />{{ listing.schedule }}
    </p>

    <div v-if="!compact" class="mt-auto pt-5">
      <div v-if="hasContact" class="grid gap-1.5 border-t border-ink/10 pt-4 text-sm">
        <p v-if="contact.name" class="font-semibold text-ink">{{ contact.name }}</p>
        <a v-if="contact.email" :href="`mailto:${contact.email}`" class="flex items-center gap-2 text-airmail hover:underline">
          <span class="lucide-mail size-4 shrink-0" aria-hidden="true" /><span class="truncate">{{ contact.email }}</span>
        </a>
        <a v-if="contact.phone" :href="`tel:${contact.phone.replace(/[^\d+]/g, '')}`" class="flex items-center gap-2 text-airmail hover:underline">
          <span class="lucide-phone size-4 shrink-0" aria-hidden="true" />{{ contact.phone }}
        </a>
        <a v-if="contact.website" :href="contact.website" target="_blank" rel="noopener nofollow" class="flex items-center gap-2 text-airmail hover:underline">
          <span class="lucide-external-link size-4 shrink-0" aria-hidden="true" /><span class="truncate">{{ site(contact.website) }}</span>
        </a>
      </div>
      <p v-else-if="!contact" class="flex items-center gap-2 border-t border-ink/10 pt-4 text-sm text-ink-soft">
        <span class="lucide-lock size-4 shrink-0" aria-hidden="true" />{{ __('How to reach them is shown to missionaries, churches and agencies.') }}
      </p>
    </div>
  </article>
</template>
