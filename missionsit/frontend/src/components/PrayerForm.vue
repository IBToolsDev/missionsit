<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// Ask for prayer. No sign-in needed: the request waits for someone on the team to read it, and
// goes on the wall only when they show it. An email, if given, is seen by the team only.
import { reactive, ref } from 'vue'
import { call } from 'frappe-ui'
import { __ } from '@/translation'

defineProps({ categories: { type: Array, default: () => [] } })

const blank = () => ({ request_title: '', request_text: '', category: '', submitter_name: '', submitter_email: '', show_name: false, website_url: '' })
const form = reactive(blank())
const sending = ref(false)
const sent = ref(false)
const error = ref('')

async function submit() {
  error.value = ''
  if (!form.request_title.trim()) {
    error.value = __('Say in a line what we can pray for.')
    return
  }
  sending.value = true
  try {
    await call('missionsit.api.web.submit_prayer_request', { ...form, show_name: form.show_name ? 1 : 0 })
    Object.assign(form, blank())
    sent.value = true
  } catch (err) {
    error.value = err?.messages?.[0] || err?.message || __('The request could not be sent. Try again.')
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <section id="ask" class="scroll-mt-24 rounded-7 bg-mist p-5 sm:p-6" aria-labelledby="ask-title">
    <h2 id="ask-title" class="heading t-h3">{{ __('Ask for prayer') }}</h2>
    <p class="mt-2 text-sm leading-6 text-ink-soft">
      {{ __('Tell us what is on your heart. Someone on our team reads every request before it goes on the wall, and we pray for each one.') }}
    </p>

    <div v-if="sent" class="mt-5 rounded-6 bg-white p-5" role="status">
      <p class="font-semibold text-sage">{{ __('Thank you. We are praying with you.') }}</p>
      <p class="mt-1 text-sm text-ink-soft">{{ __('Your request is with our team. It appears on the wall once they have read it.') }}</p>
      <button type="button" class="mt-3 text-sm font-semibold text-airmail hover:underline" @click="sent = false">{{ __('Send another request') }}</button>
    </div>

    <form v-else class="mt-5 grid gap-4" @submit.prevent="submit">
      <label class="label">
        <span>{{ __('What can we pray for?') }}</span>
        <input v-model="form.request_title" class="field" maxlength="140" required :placeholder="__('My father’s heart surgery')" />
      </label>
      <label class="label">
        <span>{{ __('Tell us more') }} <span class="font-normal text-ink-soft">{{ __('(optional)') }}</span></span>
        <textarea v-model="form.request_text" class="field font-[inherit]" rows="4" maxlength="2000" />
      </label>
      <label v-if="categories.length" class="label">
        <span>{{ __('What it is about') }} <span class="font-normal text-ink-soft">{{ __('(optional)') }}</span></span>
        <select v-model="form.category" class="field">
          <option value="">{{ __('Choose one') }}</option>
          <option v-for="c in categories" :key="c" :value="c">{{ __(c) }}</option>
        </select>
      </label>
      <label class="label">
        <span>{{ __('Your first name') }} <span class="font-normal text-ink-soft">{{ __('(optional)') }}</span></span>
        <input v-model="form.submitter_name" class="field" maxlength="140" autocomplete="given-name" />
      </label>
      <label class="flex items-start gap-2.5 text-sm" :class="form.submitter_name.trim() ? 'text-ink' : 'text-ink-soft'">
        <input v-model="form.show_name" type="checkbox" class="mt-0.5 size-4 rounded border-ink/30 text-airmail focus:ring-airmail/30" :disabled="!form.submitter_name.trim()" />
        <span>{{ __('Show my first name on the wall. Otherwise it says "{0}".', [__('Someone visiting')]) }}</span>
      </label>
      <label class="label">
        <span>{{ __('Your email') }} <span class="font-normal text-ink-soft">{{ __('(optional, only our team sees it)') }}</span></span>
        <input v-model="form.submitter_email" class="field" type="email" maxlength="140" autocomplete="email" />
      </label>
      <!-- Hidden from people; a bot that fills it in is ignored. -->
      <label class="absolute -left-[9999px]" aria-hidden="true">
        Website <input v-model="form.website_url" tabindex="-1" autocomplete="off" />
      </label>

      <p v-if="error" class="text-sm font-medium text-[#C33A3A]" role="alert">{{ error }}</p>
      <button type="submit" :disabled="sending" class="justify-self-start rounded-full bg-airmail px-5 py-2.5 text-sm font-semibold text-white hover:bg-airmail-dark disabled:opacity-60">
        {{ sending ? __('Sending…') : __('Send my request') }}
      </button>
    </form>
  </section>
</template>
