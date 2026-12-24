<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// Write to the mission, or to one missionary. No sign-in needed. A missionary's profile leads here with
// ?to= and the web address of their profile.
import { reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { call } from 'frappe-ui'
import Sent from '@/components/Sent.vue'
import { pageResource, site } from '@/data'
import { __ } from '@/translation'

const missionaries = pageResource('get_missionaries')
const route = useRoute()

const blank = () => ({ subject: '', message: '' })
const form = reactive({ ...blank(), missionary: '', sender_name: '', email: '', phone: '', website_url: '' })
const sending = ref(false)
const sent = ref(false)
const error = ref('')

// Once the list is there, and not each time it is read again: that would undo what the visitor chose.
watch(
  [() => Boolean(missionaries.data), () => route.query.to],
  ([, to]) => (form.missionary = (missionaries.data || []).some((m) => m.slug === to) ? to : ''),
  { immediate: true },
)

async function submit() {
  error.value = ''
  sending.value = true
  try {
    await call('missionsit.api.contact.send_message', { ...form })
    Object.assign(form, blank())
    sent.value = true
  } catch (err) {
    error.value = err?.messages?.[0] || err?.message || __('The message could not be sent. Try again.')
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <div class="page pt-12">
    <h1 class="heading t-h1">{{ __('Contact us') }}</h1>
    <p class="mt-3 max-w-2xl t-lead text-ink-soft">{{ __('Write to the mission, or to one of our missionaries. The answer comes by email.') }}</p>

    <div v-if="site.data && !site.data.enable_contact_form" class="mt-8 max-w-2xl rounded-7 bg-mist p-5 text-sm text-ink-soft">
      {{ __('The contact form is closed right now.') }}
    </div>

    <section v-else-if="site.data" class="mt-8 max-w-2xl rounded-7 border border-ink/10 p-5 sm:p-7" :aria-label="__('Contact Form')">
      <Sent
        v-if="sent"
        class="bg-sage-tint"
        :title="__('Thank you. We have your message.')"
        :text="__('The answer comes by email, to the address you gave.')"
        :again="__('Send another message')"
        @again="sent = false"
      />
      <form v-else class="grid gap-4 sm:grid-cols-2" @submit.prevent="submit">
        <label class="label sm:col-span-2">
          <span>{{ __('Who is it for?') }}</span>
          <select v-model="form.missionary" class="field">
            <option value="">{{ __('The mission') }}</option>
            <option v-for="m in missionaries.data || []" :key="m.slug" :value="m.slug">{{ m.display_name }}</option>
          </select>
        </label>
        <label class="label">
          <span>{{ __('Your name') }}</span>
          <input v-model="form.sender_name" class="field" maxlength="140" required autocomplete="name" />
        </label>
        <label class="label">
          <span>{{ __('Your email') }}</span>
          <input v-model="form.email" class="field" type="email" maxlength="140" required autocomplete="email" />
        </label>
        <label class="label">
          <span>{{ __('Phone') }} <span class="font-normal text-ink-soft">{{ __('(optional)') }}</span></span>
          <input v-model="form.phone" class="field" type="tel" maxlength="140" autocomplete="tel" />
        </label>
        <label class="label">
          <span>{{ __('Subject') }} <span class="font-normal text-ink-soft">{{ __('(optional)') }}</span></span>
          <input v-model="form.subject" class="field" maxlength="140" />
        </label>
        <label class="label sm:col-span-2">
          <span>{{ __('Message') }}</span>
          <textarea v-model="form.message" class="field font-[inherit]" rows="6" maxlength="2000" required />
        </label>
        <!-- Hidden from people; a bot that fills it in is ignored. -->
        <label class="absolute -left-[9999px]" aria-hidden="true">
          Website <input v-model="form.website_url" tabindex="-1" autocomplete="off" />
        </label>

        <p v-if="error" class="text-sm font-medium text-[#C33A3A] sm:col-span-2" role="alert">{{ error }}</p>
        <button type="submit" :disabled="sending" class="justify-self-start rounded-full bg-airmail px-5 py-2.5 text-sm font-semibold text-white hover:bg-airmail-dark disabled:opacity-60">
          {{ sending ? __('Sending…') : __('Send my message') }}
        </button>
      </form>
    </section>
  </div>
</template>
