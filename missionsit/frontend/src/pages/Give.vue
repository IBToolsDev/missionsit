<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { computed, ref } from 'vue'
import { Avatar } from 'frappe-ui'
import Drawing from '@/components/Drawing.vue'
import GoalBar from '@/components/GoalBar.vue'
import PageState from '@/components/PageState.vue'
import { pageResource, site } from '@/data'
import { scrollToHashWhenLoaded } from '@/scrollToHash'
import { day, daysLeft, links } from '@/utils'
import { __ } from '@/translation'

const give = pageResource('get_give')
scrollToHashWhenLoaded(give)
const query = ref('')
const monthly = ref(false)

const pages = computed(() => give.data?.pages || [])
const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return pages.value.filter(
    (p) =>
      (!monthly.value || p.allow_recurring) &&
      (!q || [p.title, p.missionary_name].some((v) => String(v || '').toLowerCase().includes(q))),
  )
})
const anyMonthly = computed(() => pages.value.some((p) => p.allow_recurring))
const giving = computed(() => site.data?.enable_donations !== false)

const WAYS = [
  { to: '/prayer-wall', icon: 'lucide-hand-heart', title: __('Pray'), text: __('Pray for what our missionaries are asking God for, and tell us what to pray for you.') },
  { to: '/trips', icon: 'lucide-plane', title: __('Go'), text: __('Join a short-term trip and see the work for yourself.') },
  { to: '/marketplace', icon: 'lucide-gift', title: __('Offer what you have'), text: __('A room, a car, your professional care or supplies, free to a missionary family.') },
]
// Where a desk user makes a gift page active.
const GIFT_PAGES_IN_DESK = `${links.desk}/mit-stewardship-donation-page`
</script>

<template>
  <div class="page pt-12">
    <h1 class="heading t-h1">{{ __('Give to the work') }}</h1>
    <p class="mt-3 max-w-2xl t-lead text-ink-soft">
      {{ __('Choose a missionary or a project. Gifts are processed securely, you get a receipt by email, and you can give once or every month.') }}
    </p>
    <p v-if="site.data && !giving" class="mt-4 rounded-4 bg-mist px-4 py-3 text-sm text-ink-soft">
      {{ __('Online giving is paused for now. To give, contact the office.') }}
    </p>

    <PageState :resource="give" v-slot="{ data }">
      <section v-if="data.pages.length" class="mt-10" aria-labelledby="pages">
        <div class="flex flex-wrap items-end justify-between gap-4">
          <h2 id="pages" class="heading t-h2">{{ __('Missionaries and funds') }}</h2>
          <div class="flex flex-wrap items-center gap-3">
            <label v-if="data.pages.length > 6" class="relative block w-full max-w-[16rem]">
              <span class="sr-only">{{ __('Search gift pages') }}</span>
              <span class="lucide-search pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-soft" aria-hidden="true" />
              <input v-model="query" type="search" class="field pl-9" :placeholder="__('Search by name')" />
            </label>
            <button v-if="anyMonthly" type="button" class="chip" :aria-pressed="monthly" @click="monthly = !monthly">
              <span class="lucide-repeat size-4" aria-hidden="true" />{{ __('Monthly giving') }}
            </button>
          </div>
        </div>
        <ul v-if="shown.length" class="mt-5 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          <li v-for="p in shown" :key="p.name" class="flex flex-col rounded-6 border border-ink/10 p-5">
            <div class="flex items-center gap-3">
              <img v-if="p.profile?.image" :src="p.profile.image" alt="" class="size-11 shrink-0 rounded-full object-cover" />
              <Avatar v-else-if="p.missionary_name" :label="p.missionary_name" size="xl" class="shrink-0" />
              <div class="min-w-0">
                <h3 class="heading t-h4">{{ p.title }}</h3>
                <RouterLink
                  v-if="p.profile"
                  :to="`/missionaries/${encodeURIComponent(p.profile.slug)}`"
                  class="block truncate text-sm text-ink-soft hover:text-airmail"
                >
                  {{ __('For {0}', [p.missionary_name]) }}
                </RouterLink>
                <p v-else-if="p.missionary_name" class="truncate text-sm text-ink-soft">{{ __('For {0}', [p.missionary_name]) }}</p>
              </div>
            </div>
            <GoalBar class="mt-5" :raised="p.raised" :goal="p.goal_amount" :currency="p.currency" />
            <div class="mt-auto flex flex-wrap items-center gap-x-3 gap-y-2 pt-5">
              <a v-if="giving" :href="links.give(p.slug)" class="inline-flex rounded-full bg-harvest px-4 py-2 text-sm font-semibold text-white hover:bg-harvest-dark">
                {{ __('Give') }}
              </a>
              <span v-if="p.allow_recurring" class="inline-flex items-center gap-1 text-xs text-ink-soft">
                <span class="lucide-repeat size-3.5" aria-hidden="true" />{{ __('Monthly giving available') }}
              </span>
            </div>
          </li>
        </ul>
        <p v-else class="mt-6 text-ink-soft">
          {{ __('Nothing matches.') }}
          <button type="button" class="font-semibold text-airmail hover:underline" @click="(query = ''), (monthly = false)">{{ __('Show every gift page') }}</button>
        </p>
      </section>

      <section v-if="data.campaigns.length" class="mt-14" aria-labelledby="campaigns">
        <h2 id="campaigns" class="heading t-h2 scroll-mt-24">{{ __('Campaigns') }}</h2>
        <p class="mt-2 text-ink-soft">{{ __('Projects with a goal and an end date.') }}</p>
        <ul class="mt-5 grid gap-6 md:grid-cols-2">
          <!-- The whole card opens the campaign. -->
          <li v-for="c in data.campaigns" :key="c.name" class="group relative flex flex-col rounded-6 bg-mist p-5">
            <p class="flex flex-wrap gap-x-3 text-sm text-ink-soft">
              <span>{{ __(c.campaign_type || 'Campaign') }}</span>
              <span v-if="daysLeft(c.end_date)" class="font-medium text-ink" :title="__('Ends {0}', [day(c.end_date)])">{{ daysLeft(c.end_date) }}</span>
            </p>
            <h3 class="heading t-h3 mt-1">
              <RouterLink :to="`/campaigns/${encodeURIComponent(c.name)}`" class="after:absolute after:inset-0 after:rounded-6 group-hover:text-airmail">{{ c.campaign_name }}</RouterLink>
            </h3>
            <RouterLink v-if="c.profile" :to="`/missionaries/${encodeURIComponent(c.profile.slug)}`" class="relative z-[1] mt-1 self-start text-sm text-ink-soft hover:text-airmail">
              {{ __('For {0}', [c.missionary_name]) }}
            </RouterLink>
            <p v-else-if="c.missionary_name" class="mt-1 text-sm text-ink-soft">{{ __('For {0}', [c.missionary_name]) }}</p>
            <p v-if="c.description" class="mt-3 line-clamp-3 text-[15px] leading-7 text-ink-soft">{{ c.description }}</p>
            <GoalBar class="mt-auto pt-5" :raised="c.amount_raised" :goal="c.goal_amount" />
          </li>
        </ul>
      </section>

      <div v-if="!data.pages.length && !data.campaigns.length" class="mt-10 grid gap-6 rounded-7 bg-mist p-6 sm:grid-cols-[auto_1fr] sm:p-8">
        <Drawing name="wheat" class="in-harvest -ml-6 w-24 sm:ml-0" />
        <div>
          <h2 class="heading t-h3">{{ __('There is nowhere to give online yet') }}</h2>
          <p class="mt-2 max-w-xl text-ink-soft">{{ __('Gift pages appear here once one is made active. Until then, contact the office to give.') }}</p>
          <a
            v-if="site.data?.user?.is_desk_user"
            :href="GIFT_PAGES_IN_DESK"
            class="mt-5 inline-flex items-center gap-2 rounded-full bg-airmail px-4 py-2 text-sm font-semibold text-white hover:bg-airmail-dark"
          >
            <span class="lucide-plus size-4" aria-hidden="true" />{{ __('Make a gift page in the desk') }}
          </a>
        </div>
      </div>
    </PageState>

    <section class="mt-16 border-t border-ink/10 pt-10" aria-labelledby="ways">
      <h2 id="ways" class="heading t-h2">{{ __('Other ways to help') }}</h2>
      <ul class="mt-6 grid gap-5 md:grid-cols-3">
        <li v-for="w in WAYS" :key="w.to">
          <RouterLink :to="w.to" class="group flex h-full gap-4 rounded-6 border border-ink/10 p-5 hover:border-airmail">
            <span class="grid size-10 shrink-0 place-items-center rounded-full bg-airmail-tint text-airmail" aria-hidden="true">
              <span :class="w.icon" class="size-5" />
            </span>
            <span>
              <span class="heading t-h4 block group-hover:text-airmail">{{ w.title }}</span>
              <span class="mt-1 block text-sm leading-6 text-ink-soft">{{ w.text }}</span>
            </span>
          </RouterLink>
        </li>
      </ul>
    </section>
  </div>
</template>
