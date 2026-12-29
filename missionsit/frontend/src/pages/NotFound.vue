<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import Drawing from '@/components/Drawing.vue'
</script>

<template>
  <div class="page py-20">
    <Drawing name="signpost" class="-ml-6 w-24" />
    <h1 class="heading t-h1 mt-6">{{ __('This page is not here') }}</h1>
    <p class="mt-3 t-lead text-ink-soft">{{ __('The link may be old, or the page may have moved.') }}</p>
    <RouterLink to="/" class="mt-6 inline-flex rounded-full bg-airmail px-5 py-3 text-sm font-semibold text-white hover:bg-airmail-dark">{{ __('Go to the home page') }}</RouterLink>
  </div>
</template>
