<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { renderMarkdown } from '@/utils/markdown'
import { renderMermaidIn } from '@/utils/mermaid'

const props = defineProps<{ source: string }>()

const root = ref<HTMLElement | null>(null)
const html = computed(() => renderMarkdown(props.source || ''))

let timer: number | undefined

function scheduleRender() {
  window.clearTimeout(timer)
  timer = window.setTimeout(() => {
    if (root.value) void renderMermaidIn(root.value)
  }, 30)
}

watch(html, async () => {
  await nextTick()
  scheduleRender()
})

onMounted(async () => {
  await nextTick()
  scheduleRender()
})

onBeforeUnmount(() => {
  window.clearTimeout(timer)
})
</script>

<template>
  <div ref="root" class="markdown-body" v-html="html"></div>
</template>
