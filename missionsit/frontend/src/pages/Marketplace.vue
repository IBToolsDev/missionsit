<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { computed, ref } from 'vue'
import Drawing from '@/components/Drawing.vue'
import ListingCard from '@/components/ListingCard.vue'
import ListingForm from '@/components/ListingForm.vue'
import PageState from '@/components/PageState.vue'
import { pageResource, site } from '@/data'
import { typeIcon } from '@/marketplace'
import { scrollToHashWhenLoaded } from '@/scrollToHash'
import { links, plural } from '@/utils'

const market = pageResource('get_marketplace')
scrollToHashWhenLoaded(market)
const type = ref('')
const query = ref('')

const listings = computed(() => market.data?.listings || [])
// Only the kinds that have a listing, in the order the desk lists them, each with its count.
const types = computed(() =>
  (market.data?.types || [])
    .map((t) => ({ type: t, count: listings.value.filter((l) => l.type === t).length }))
    .filter((t) => t.count),
)
const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return listings.value.filter(
    (l) =>
      (!type.value || l.type === type.value) &&
      (!q || [l.title, l.description, l.offered_by, l.place, l.type].some((v) => String(v || '').toLowerCase().includes(q))),
  )
})
</script>

<template>
  <div class="page pt-12">
    <div class="flex flex-wrap items-end justify-between gap-6">
      <div class="max-w-2xl">
        <h1 class="heading t-h1">{{ __('Marketplace') }}</h1>
        <p class="t-lead mt-3 text-ink-soft">
          {{ __('Free resources for missionaries: a place to stay on furlough, a car to borrow, care from a doctor or counselor, books and supplies for the field. Given by churches, businesses and families.') }}
        </p>
      </div>
      <a
        v-if="site.data?.enable_marketplace_posts"
        href="#post"
        class="rounded-full bg-harvest px-5 py-3 text-sm font-semibold text-white hover:bg-harvest-dark"
      >
        {{ __('Post a free resource') }}
      </a>
    </div>

    <PageState :resource="market" v-slot="{ data }">
      <p v-if="!data.can_see_contacts && listings.length" class="mt-8 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-5 bg-mist px-4 py-3 text-sm text-ink-soft">
        <span class="lucide-lock size-4 shrink-0" aria-hidden="true" />
        <template v-if="data.signed_in">{{ __('How to reach each one is shown to missionaries, churches and agencies. If you are one of them, ask the office to give your account its role.') }}</template>
        <template v-else>
          {{ __('Missionary, church or agency? Sign in to see how to reach each one.') }}
          <a :href="links.signIn('/missions/marketplace')" class="font-semibold text-airmail hover:underline">{{ __('Sign in') }}</a>
        </template>
      </p>

      <div v-if="listings.length" class="mt-8 grid gap-4">
        <label class="relative block max-w-md">
          <span class="sr-only">{{ __('Search the Marketplace') }}</span>
          <span class="lucide-search pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-soft" aria-hidden="true" />
          <input v-model="query" type="search" class="field pl-9" :placeholder="__('Search: dental, Ohio, minivan')" />
        </label>
        <div v-if="types.length > 1" class="flex flex-wrap gap-2" role="group" :aria-label="__('Filter by kind')">
          <button type="button" class="chip" :aria-pressed="!type" @click="type = ''">{{ __('Everything') }} <span class="tabular-nums opacity-70">{{ listings.length }}</span></button>
          <button v-for="t in types" :key="t.type" type="button" class="chip" :aria-pressed="type === t.type" @click="type = t.type">
            <span :class="typeIcon(t.type)" class="size-4" aria-hidden="true" />{{ __(t.type) }} <span class="tabular-nums opacity-70">{{ t.count }}</span>
          </button>
        </div>
      </div>

      <div v-if="shown.length" class="mt-6 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
        <ListingCard v-for="l in shown" :key="l.name" :listing="l" />
      </div>
      <div v-else-if="listings.length" class="mt-6 rounded-6 border border-dashed border-ink/15 px-6 py-10 text-center text-ink-soft">
        {{ __('Nothing matches.') }}
        <button type="button" class="font-semibold text-airmail hover:underline" @click="(query = ''), (type = '')">{{ __('Show everything') }}</button>
      </div>
      <div v-else class="mt-10 rounded-6 border border-dashed border-ink/15 px-6 py-12 text-center">
        <Drawing name="crate" class="in-harvest" />
        <p class="mt-5 font-medium text-ink">{{ __('Nothing has been posted yet.') }}</p>
        <p class="mt-1 text-sm text-ink-soft">
          <template v-if="site.data?.enable_marketplace_posts">{{ __('Have something to give?') }} <a href="#post" class="font-semibold text-airmail hover:underline">{{ __('Be the first to post') }}</a></template>
          <template v-else>{{ __('Free resources appear here once our team adds them.') }}</template>
        </p>
      </div>
      <p v-if="shown.length && (query || type)" class="mt-4 text-sm text-ink-soft">{{ plural(shown.length, __('1 resource shown.'), __('{0} resources shown.')) }}</p>

      <ListingForm v-if="site.data?.enable_marketplace_posts" class="mt-16" :types="data.types" />
    </PageState>
  </div>
</template>
