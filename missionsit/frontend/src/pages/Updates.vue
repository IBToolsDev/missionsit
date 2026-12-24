<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// Where the link in an updates email leads: start a missionary's updates, or stop them. Opening the page
// changes nothing, because mail scanners open every link.
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { createResource } from 'frappe-ui'
import Drawing from '@/components/Drawing.vue'
import Loading from '@/components/Loading.vue'
import { __ } from '@/translation'

const { key = '' } = useRoute().query
const signup = createResource({ url: '/api/method/missionsit.api.contact.get_subscription', params: { key }, auto: true })
const change = createResource({
  url: '/api/method/missionsit.api.contact.change_subscription',
  onSuccess(data) {
    signup.data = data
    changed.value = true
  },
})
const changed = ref(false)

const words = computed(() => {
  const { missionary, email, status } = signup.data
  return {
    Pending: {
      title: __('Do you want updates from {0}?', [missionary]),
      text: __('News and prayer requests, sent to {0}. You can stop them at any time.', [email]),
      yes: __('Yes, send them'),
      no: __('No, do not send them'),
    },
    Confirmed: {
      title: __('You get updates from {0}', [missionary]),
      text: __('They go to {0}.', [email]),
      no: __('Stop these updates'),
    },
    Unsubscribed: {
      title: __('You get no updates from {0}', [missionary]),
      text: __('No more letters or prayer team emails go to {0}.', [email]),
      yes: __('Get them again'),
    },
  }[status]
})
const failed = computed(() => (signup.error?.exc_type === 'DoesNotExistError' ? '' : signup.error?.messages?.[0] || signup.error?.message))
</script>

<template>
  <div class="page max-w-2xl py-16 text-center">
    <Loading v-if="signup.loading && !signup.data" />
    <template v-else-if="signup.data">
      <h1 class="heading t-h2">{{ words.title }}</h1>
      <p class="mt-3 text-ink-soft" :role="changed ? 'status' : undefined">
        <span v-if="changed" class="done-line mb-1 justify-center font-semibold text-sage"><Drawing name="done" />{{ __('Your choice is saved.') }}</span>
        {{ words.text }}
      </p>
      <div class="mt-6 flex flex-wrap justify-center gap-3">
        <button v-if="words.yes" type="button" :disabled="change.loading" class="rounded-full bg-airmail px-5 py-3 text-sm font-semibold text-white hover:bg-airmail-dark disabled:opacity-60" @click="change.submit({ key, subscribe: 1 })">
          {{ words.yes }}
        </button>
        <button v-if="words.no" type="button" :disabled="change.loading" class="rounded-full border border-ink/15 px-5 py-3 text-sm font-semibold hover:border-airmail hover:text-airmail disabled:opacity-60" @click="change.submit({ key, subscribe: 0 })">
          {{ words.no }}
        </button>
      </div>
      <p v-if="change.error" class="mt-4 text-sm font-medium text-[#C33A3A]" role="alert">{{ change.error.messages?.[0] || change.error.message }}</p>
    </template>
    <template v-else-if="signup.error">
      <Drawing name="signpost" />
      <h1 class="heading t-h2 mt-5">{{ failed ? __('This page did not load') : __('This link does not work') }}</h1>
      <p class="mt-3 text-ink-soft">{{ failed || __('Open the link in the email again, or sign up on the missionary’s page.') }}</p>
      <RouterLink to="/missionaries" class="mt-6 inline-flex rounded-full bg-airmail px-5 py-3 text-sm font-semibold text-white hover:bg-airmail-dark">{{ __('See our missionaries') }}</RouterLink>
    </template>
  </div>
</template>
