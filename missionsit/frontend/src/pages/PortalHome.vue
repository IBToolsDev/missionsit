<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { ref } from 'vue'
import { createResource } from 'frappe-ui'
import PageState from '@/components/PageState.vue'
import { readOnPull } from '@/data'
import { day, money } from '@/utils'
import { __, lang } from '@/translation'

// The words either side of the amount, which is set in bold.
const given = __('You have given {0} this year. Thank you.').split('{0}')

// The portal layout only renders this once someone is signed in.
const portal = createResource({ url: '/api/method/missionsit.api.web.get_portal', auto: true })
readOnPull(portal)

// The gift by card that the giver is asked about before it stops.
const stopping = ref('')
const stop = createResource({
  url: '/api/method/missionsit.api.giving.stop_gift',
  onSuccess() {
    stopping.value = ''
    portal.reload()
  },
})
function ask(name) {
  stop.error = null
  stopping.value = name
}

// One amount for each currency: "$65.75 and £300".
const total = (given) =>
  given.length ? new Intl.ListFormat(lang).format(given.map((g) => money(g.amount, g.currency, true))) : money(0)

const STATUS_TONE = {
  Accepted: 'bg-sage-tint text-sage',
  Submitted: 'bg-airmail-tint text-airmail',
  'Under Review': 'bg-airmail-tint text-airmail',
  Waitlist: 'bg-harvest-tint text-harvest-dark',
  Rejected: 'bg-mist text-ink-soft',
  Giving: 'bg-sage-tint text-sage',
  Active: 'bg-sage-tint text-sage',
  Promised: 'bg-airmail-tint text-airmail',
  Paused: 'bg-harvest-tint text-harvest-dark',
}
</script>

<template>
  <div>
    <PageState :resource="portal" v-slot="{ data }">
      <h1 class="heading t-h1">{{ __('Welcome back, {0}', [data.user.first_name]) }}</h1>
      <p v-if="data.linked" class="mt-3 t-lead text-ink-soft">
        {{ given[0] }}<strong class="text-ink">{{ total(data.given_this_year) }}</strong>{{ given[1] }}
      </p>
      <p v-else class="mt-3 max-w-2xl t-lead text-ink-soft">
        {{ __('Your gifts are not linked to this account yet. They will appear here once the office links your supporter record to {0}.', [data.user.name]) }}
      </p>

      <div class="mt-10 grid gap-10 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <section aria-labelledby="gifts">
          <h2 id="gifts" class="heading t-h2">{{ __('Your gifts') }}</h2>
          <table v-if="data.donations.length" class="mt-4 w-full text-left text-sm">
            <thead class="border-b border-ink/10 text-ink-soft">
              <tr>
                <th class="py-2 font-medium">{{ __('Date') }}</th>
                <th class="py-2 font-medium">{{ __('For') }}</th>
                <th class="py-2 text-right font-medium">{{ __('Amount') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="d in data.donations" :key="d.name" class="border-b border-ink/10">
                <td class="py-3 tabular-nums">{{ day(d.donation_date) }}</td>
                <td class="py-3">{{ d.missionary_name || d.fund }}</td>
                <td class="py-3 text-right font-semibold tabular-nums">{{ money(d.amount, d.currency, true) }}</td>
              </tr>
            </tbody>
          </table>
          <p v-else class="mt-4 text-ink-soft">{{ __('No gifts yet.') }} <RouterLink to="/give" class="font-semibold text-airmail hover:underline">{{ __('Find a missionary to give to') }}</RouterLink></p>
        </section>

        <div class="grid content-start gap-8">
          <section aria-labelledby="monthly">
            <h2 id="monthly" class="heading t-h3">{{ __('Ongoing giving') }}</h2>
            <ul v-if="data.recurring.length || data.pledges.length" class="mt-3 grid gap-3">
              <li v-for="r in [...data.recurring, ...data.pledges]" :key="r.name" class="rounded-4 border border-ink/10 p-4">
                <div class="flex items-center justify-between gap-3">
                  <span class="font-semibold">{{ money(r.amount, r.currency, true) }} {{ __(r.frequency || '').toLowerCase() }}</span>
                  <span class="rounded-full px-2 py-0.5 text-xs font-medium" :class="STATUS_TONE[r.status]">{{ __(r.status) }}</span>
                </div>
                <p class="mt-1 text-sm text-ink-soft">
                  {{ r.next_payment_date && r.status === 'Active' ? __('For {0}, next on {1}', [r.missionary_name, day(r.next_payment_date)]) : __('For {0}', [r.missionary_name]) }}
                </p>
                <button v-if="r.can_stop && stopping !== r.name" type="button" class="mt-3 text-sm font-semibold text-airmail hover:underline" @click="ask(r.name)">{{ __('Stop this gift') }}</button>
                <div v-if="stopping === r.name" class="mt-3 text-sm">
                  <p>{{ __('Stop this gift now? Your card is not charged again.') }}</p>
                  <div class="mt-3 flex flex-wrap gap-3">
                    <button type="button" :disabled="stop.loading" class="rounded-full bg-airmail px-4 py-2 font-semibold text-white hover:bg-airmail-dark disabled:opacity-60" @click="stop.submit({ name: r.name })">{{ __('Yes, stop it') }}</button>
                    <button type="button" :disabled="stop.loading" class="rounded-full border border-ink/15 px-4 py-2 font-semibold hover:border-airmail hover:text-airmail disabled:opacity-60" @click="ask('')">{{ __('No, keep it') }}</button>
                  </div>
                  <p v-if="stop.error" class="mt-3 font-medium text-[#C33A3A]" role="alert">{{ stop.error.messages?.[0] || stop.error.message }}</p>
                </div>
              </li>
            </ul>
            <p v-else class="mt-3 text-sm text-ink-soft">{{ __('You have no monthly gifts or pledges.') }}</p>
          </section>

          <section aria-labelledby="applications">
            <h2 id="applications" class="heading t-h3">{{ __('Trip applications') }}</h2>
            <ul v-if="data.applications.length" class="mt-3 grid gap-3">
              <li v-for="a in data.applications" :key="a.name" class="flex items-center justify-between gap-3 rounded-4 border border-ink/10 p-4">
                <span>
                  <span class="block font-semibold">{{ a.trip }}</span>
                  <span class="text-sm text-ink-soft">{{ __('Applied {0}', [day(a.application_date)]) }}</span>
                </span>
                <span class="rounded-full px-2 py-0.5 text-xs font-medium" :class="STATUS_TONE[a.status]">{{ __(a.status) }}</span>
              </li>
            </ul>
            <p v-else class="mt-3 text-sm text-ink-soft">
              {{ __('No applications.') }} <RouterLink to="/portal/trips" class="font-semibold text-airmail hover:underline">{{ __('See upcoming trips') }}</RouterLink>
            </p>
          </section>
        </div>
      </div>
    </PageState>
  </div>
</template>
