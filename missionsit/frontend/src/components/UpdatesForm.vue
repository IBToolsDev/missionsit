<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// Sign up for one missionary's updates. The signup counts once the visitor confirms it from the email
// that follows (pages/Updates.vue).
import { reactive, ref } from 'vue'
import { call } from 'frappe-ui'
import Sent from '@/components/Sent.vue'
import { __ } from '@/translation'

const props = defineProps({
  // The web address of the missionary's profile, and their first name.
  missionary: { type: String, required: true },
  name: { type: String, required: true },
})

const form = reactive({ full_name: '', email: '', website_url: '' })
const sending = ref(false)
const sent = ref(false)
const error = ref('')

async function submit() {
  error.value = ''
  sending.value = true
  try {
    await call('missionsit.api.contact.sign_up', { missionary: props.missionary, ...form })
    sent.value = true
  } catch (err) {
    error.value = err?.messages?.[0] || err?.message || __('The signup could not be sent. Try again.')
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <section class="rounded-6 border border-ink/10 p-5" aria-labelledby="updates-title">
    <h2 id="updates-title" class="heading t-h4">{{ __('Get updates from {0}', [name]) }}</h2>
    <Sent
      v-if="sent"
      class="mt-3 bg-sage-tint"
      :title="__('Thank you. Check your email.')"
      :text="__('We sent a link to {0}. The updates start once you confirm on the page it opens.', [form.email])"
      :again="__('Use another address')"
      @again="sent = false"
    />
    <template v-else>
      <p class="mt-1 text-sm leading-6 text-ink-soft">{{ __('News and prayer requests by email. You can stop them at any time.') }}</p>
      <form class="mt-4 grid gap-3" @submit.prevent="submit">
        <label class="label">
          <span>{{ __('Your name') }}</span>
          <input v-model="form.full_name" class="field" maxlength="140" required autocomplete="name" />
        </label>
        <label class="label">
          <span>{{ __('Your email') }}</span>
          <input v-model="form.email" class="field" type="email" maxlength="140" required autocomplete="email" />
        </label>
        <!-- Hidden from people; a bot that fills it in is ignored. -->
        <label class="absolute -left-[9999px]" aria-hidden="true">
          Website <input v-model="form.website_url" tabindex="-1" autocomplete="off" />
        </label>
        <p v-if="error" class="text-sm font-medium text-[#C33A3A]" role="alert">{{ error }}</p>
        <button type="submit" :disabled="sending" class="mt-1 rounded-full bg-airmail px-4 py-2.5 text-sm font-semibold text-white hover:bg-airmail-dark disabled:opacity-60">
          {{ sending ? __('Sending…') : __('Sign me up') }}
        </button>
      </form>
    </template>
  </section>
</template>
