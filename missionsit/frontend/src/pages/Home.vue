<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { computed } from 'vue'
import DeparturesBoard from '@/components/DeparturesBoard.vue'
import MissionaryList from '@/components/MissionaryList.vue'
import GoalBar from '@/components/GoalBar.vue'
import PageState from '@/components/PageState.vue'
import ChurchMap from '@/components/ChurchMap.vue'
import ListingCard from '@/components/ListingCard.vue'
import PrayerCard from '@/components/PrayerCard.vue'
import { site, pageResource, directory, loadDirectory } from '@/data'
import { links, plural } from '@/utils'
import { __ } from '@/translation'

const home = pageResource('get_home')
loadDirectory()
const churches = computed(() => directory.data?.churches || [])

// One plain sentence about the work, rather than a row of big numbers.
const reach = computed(() => {
  const c = site.data?.counts
  if (!c?.missionaries) return ''
  const people = plural(c.missionaries, __('1 missionary'), __('{0} missionaries'))
  const places = plural(c.countries, __('1 country'), __('{0} countries'))
  return __('{0} serving in {1}.', [people, places])
})
</script>

<template>
  <section class="border-b border-ink/10 bg-gradient-to-b from-mist to-white">
    <div class="page grid items-center gap-10 py-14 lg:grid-cols-[1.05fr_1fr] lg:py-20">
      <div>
        <h1 class="heading t-hero">{{ __('Go ye into all the world.') }}</h1>
        <p class="mt-5 max-w-[34rem] t-lead leading-8 text-ink-soft">
          {{ site.data?.welcome || __('We send missionaries to the field and stand behind them in prayer and giving. Meet them, join a short-term trip, or give to the work.') }}
        </p>
        <p v-if="reach" class="mt-3 text-base font-medium text-airmail">{{ reach }}</p>
        <div class="mt-8 flex flex-wrap gap-3">
          <RouterLink to="/missionaries" class="rounded-full bg-airmail px-5 py-3 text-sm font-semibold text-white hover:bg-airmail-dark">
            {{ __('Meet our missionaries') }}
          </RouterLink>
          <RouterLink to="/give" class="rounded-full bg-harvest px-5 py-3 text-sm font-semibold text-white hover:bg-harvest-dark">
            {{ __('Give to the work') }}
          </RouterLink>
        </div>
      </div>
      <DeparturesBoard :trips="home.data?.departures || []" />
    </div>
  </section>

  <PageState :resource="home" v-slot="{ data }">
    <section v-if="data.missionaries.length" class="page pt-16" aria-labelledby="sent">
      <div class="mb-6 flex items-end justify-between gap-4">
        <div>
          <h2 id="sent" class="heading t-h2">{{ __('The people we send') }}</h2>
          <p class="mt-2 text-ink-soft">{{ __('Each one is on the field, at home on assignment, or raising support to go.') }}</p>
        </div>
        <RouterLink to="/missionaries" class="shrink-0 text-sm font-semibold text-airmail hover:underline">{{ __('See everyone') }}</RouterLink>
      </div>
      <MissionaryList :missionaries="data.missionaries" />
    </section>

    <section v-if="data.prayers?.length || site.data?.enable_prayer_requests" class="page pt-16" aria-labelledby="pray-home">
      <div class="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 id="pray-home" class="heading t-h2">{{ __('Pray with us') }}</h2>
          <p class="mt-2 text-ink-soft">
            <template v-if="data.praying_count">{{ plural(data.praying_count, __('1 request is on the Prayer Wall. Pray for one and tap to say you did.'), __('{0} requests are on the Prayer Wall. Pray for one and tap to say you did.')) }}</template>
            <template v-else>{{ __('Bring what is on your heart, and pray for what our missionaries ask.') }}</template>
          </p>
        </div>
        <div class="flex shrink-0 gap-4 text-sm font-semibold">
          <RouterLink v-if="site.data?.enable_prayer_requests" :to="{ path: '/prayer-wall', hash: '#ask' }" class="text-airmail hover:underline">{{ __('Ask for prayer') }}</RouterLink>
          <RouterLink to="/prayer-wall" class="text-airmail hover:underline">{{ __('The Prayer Wall') }}</RouterLink>
        </div>
      </div>
      <div v-if="data.prayers?.length" class="grid gap-5 md:grid-cols-3">
        <PrayerCard v-for="r in data.prayers" :key="r.name" :request="r" />
      </div>
    </section>

    <section class="page pt-16" aria-labelledby="directory-home">
      <div class="grid items-center gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <div>
          <h2 id="directory-home" class="heading t-h2">{{ __('Church Directory') }}</h2>
          <p class="t-lead mt-3 text-ink-soft">
            {{ __('Churches that welcome missionaries, on one map. Know one that is missing? Add it, or send a whole list, and our team checks each before it appears.') }}
          </p>
          <p v-if="directory.data" class="mt-2 font-medium text-airmail">
            {{ plural(churches.length, __('1 church on the map'), __('{0} churches on the map')) }}
          </p>
          <div class="mt-6 flex flex-wrap gap-3">
            <RouterLink to="/directory" class="rounded-full bg-airmail px-5 py-3 text-sm font-semibold text-white hover:bg-airmail-dark">{{ __('Open the directory') }}</RouterLink>
            <RouterLink :to="{ path: '/directory', hash: '#submit-title' }" class="rounded-full border border-ink/15 px-5 py-3 text-sm font-semibold hover:border-airmail hover:text-airmail">{{ __('Add a church') }}</RouterLink>
          </div>
        </div>
        <RouterLink to="/directory" :aria-label="__('Open the Church Directory map')" class="block">
          <ChurchMap :churches="churches" height="20rem" :interactive="false" />
        </RouterLink>
      </div>
    </section>

    <section v-if="data.listings?.length || site.data?.enable_marketplace_posts" class="page pt-16" aria-labelledby="market-home">
      <div class="rounded-7 bg-harvest-tint/70 p-6 sm:p-8">
        <div class="flex flex-wrap items-end justify-between gap-4">
          <div class="max-w-xl">
            <h2 id="market-home" class="heading t-h2">{{ __('Give what you have') }}</h2>
            <p class="mt-2 text-ink-soft">
              {{ __("A room for furlough, a car to borrow, care from a doctor or counselor, books for the field. The Marketplace puts free resources in missionaries' hands.") }}
            </p>
          </div>
          <div class="flex flex-wrap gap-3">
            <RouterLink to="/marketplace" class="rounded-full bg-ink px-5 py-3 text-sm font-semibold text-white hover:bg-ink-soft">
              {{ data.listing_count ? __('See all {0}', [data.listing_count]) : __('Open the Marketplace') }}
            </RouterLink>
            <RouterLink
              v-if="site.data?.enable_marketplace_posts"
              :to="{ path: '/marketplace', hash: '#post' }"
              class="rounded-full border border-ink/15 bg-white px-5 py-3 text-sm font-semibold hover:border-harvest hover:text-harvest-dark"
            >
              {{ __('Post a free resource') }}
            </RouterLink>
          </div>
        </div>
        <div v-if="data.listings?.length" class="mt-6 grid gap-5 md:grid-cols-3">
          <RouterLink v-for="l in data.listings" :key="l.name" to="/marketplace" class="block rounded-6 transition-shadow hover:shadow-md">
            <ListingCard :listing="l" compact class="h-full" />
          </RouterLink>
        </div>
      </div>
    </section>

    <section v-if="data.pages.length || data.campaigns.length" class="page pt-16" aria-labelledby="give-home">
      <div class="mb-6 flex items-end justify-between gap-4">
        <div>
          <h2 id="give-home" class="heading t-h2">{{ __('Where your gift goes') }}</h2>
          <p class="mt-2 text-ink-soft">{{ __('Every gift goes to a named missionary or project, and you can see how close each one is.') }}</p>
        </div>
        <RouterLink to="/give" class="shrink-0 text-sm font-semibold text-airmail hover:underline">{{ __('All ways to give') }}</RouterLink>
      </div>
      <div class="grid gap-6 md:grid-cols-3">
        <article v-for="c in data.campaigns" :key="c.name" class="group relative rounded-6 border border-ink/10 p-5 hover:border-airmail">
          <p class="text-sm text-ink-soft">{{ __(c.campaign_type || 'Campaign') }}</p>
          <h3 class="heading t-h3 mt-1">
            <RouterLink :to="`/campaigns/${encodeURIComponent(c.name)}`" class="after:absolute after:inset-0 after:rounded-6 group-hover:text-airmail">{{ c.campaign_name }}</RouterLink>
          </h3>
          <p v-if="c.missionary_name" class="mt-1 text-sm text-ink-soft">{{ __('For {0}', [c.missionary_name]) }}</p>
          <GoalBar class="mt-5" :raised="c.amount_raised" :goal="c.goal_amount" />
        </article>
        <article v-for="p in data.pages" :key="p.name" class="flex flex-col rounded-6 border border-ink/10 p-5">
          <h3 class="heading t-h3">{{ p.title }}</h3>
          <p v-if="p.missionary_name" class="mt-1 text-sm text-ink-soft">{{ __('For {0}', [p.missionary_name]) }}</p>
          <GoalBar class="mt-5" :raised="p.raised" :goal="p.goal_amount" :currency="p.currency" />
          <a v-if="site.data?.enable_donations !== false" :href="links.give(p.slug)" class="mt-5 inline-flex self-start rounded-full bg-harvest px-4 py-2 text-sm font-semibold text-white hover:bg-harvest-dark">
            {{ __('Give') }}
          </a>
        </article>
      </div>
    </section>
  </PageState>
</template>
