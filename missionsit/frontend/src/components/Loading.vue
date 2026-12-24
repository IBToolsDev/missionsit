<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A plane circles the globe while a page waits for its data.
import Drawing from '@/components/Drawing.vue'
</script>

<template>
  <div class="py-20" role="status">
    <Drawing name="globe" class="is-loading is-late" />
    <span class="sr-only">{{ __('Loading…') }}</span>
  </div>
</template>
