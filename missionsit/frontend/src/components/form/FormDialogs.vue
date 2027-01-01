<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// Draws the questions and small forms of form/dialogs.js, over the page.
import { ref } from 'vue'
import FormLayout from '@/components/form/FormLayout.vue'
import { dialogs } from '@/form/dialogs'
import { layoutOf } from '@/form/model'
import { messageOf } from '@/form/request'
import { __ } from '@/translation'

const problem = ref('')
const isBusy = ref(false)
const show = (el) => el && !el.open && el.showModal?.()
function dismiss(dialog) {
  problem.value = ''
  dialog.onClose?.()
  dialog.close()
}
async function accept(dialog) {
  if (isBusy.value) return
  if (dialog.kind !== 'form') {
    dialog.close()
    dialog.onYes?.()
    return
  }
  if (dialog.model.findMissing().length) return
  const values = Object.fromEntries(Object.entries(dialog.model.toSave()).filter(([, value]) => value !== null))
  if (dialog.closeFirst) {
    dialog.close()
    Promise.resolve(dialog.onSubmit?.(values)).catch((error) => console.error(error))
    return
  }
  isBusy.value = true
  try {
    await dialog.onSubmit?.(values)
  } catch (error) {
    problem.value = messageOf(error)
  }
  isBusy.value = false
}
const sections = (dialog) => layoutOf(dialog.model.fields).flatMap((tab) => tab.sections)
</script>

<template>
  <Teleport to="body">
    <dialog
      v-for="dialog in dialogs"
      :key="dialog.id"
      :ref="show"
      class="form-dialog w-[min(32rem,calc(100vw-2rem))] rounded-6 border-0 bg-white p-0 text-ink shadow-2xl"
      :aria-label="dialog.title || __('Question')"
      @cancel.prevent="dismiss(dialog)"
    >
      <form class="p-5 sm:p-6" novalidate @submit.prevent="accept(dialog)">
        <h2 v-if="dialog.title" class="heading t-h4 mb-4">{{ dialog.title }}</h2>
        <FormLayout v-if="dialog.kind === 'form'" :model="dialog.model" :sections="sections(dialog)" plain />
        <p v-else class="whitespace-pre-line text-[15px] leading-relaxed">{{ dialog.message }}</p>
        <p v-if="problem" class="mt-3 text-sm text-[#B3261E]" role="alert">{{ problem }}</p>
        <div class="mt-6 flex flex-wrap justify-end gap-2">
          <button v-if="dialog.kind !== 'message'" type="button" class="rounded-full border border-ink/15 px-4 py-2 text-sm font-medium hover:border-airmail" @click="dismiss(dialog)">{{ __('Cancel') }}</button>
          <button v-if="dialog.other" type="button" class="rounded-full border border-ink/15 px-4 py-2 text-sm font-medium hover:border-airmail" @click="dialog.onOther()">{{ dialog.other }}</button>
          <button type="submit" class="rounded-full px-4 py-2 text-sm font-semibold text-white disabled:opacity-60" :class="dialog.danger ? 'bg-[#B3261E] hover:bg-[#8F1D17]' : 'bg-airmail hover:bg-airmail-dark'" :disabled="isBusy">
            {{ dialog.kind === 'message' ? __('OK') : dialog.label || dialog.yes || (dialog.kind === 'form' ? __('Save') : __('Yes')) }}
          </button>
        </div>
      </form>
    </dialog>
  </Teleport>
</template>
