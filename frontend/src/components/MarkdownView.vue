<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { useThemeStore } from '@/stores/theme'
import { renderMarkdown } from '@/utils/markdown'
import { refreshMermaidIn, renderMermaidIn } from '@/utils/mermaid'

const props = defineProps<{ source: string; citationCount?: number }>()

const theme = useThemeStore()
const root = ref<HTMLElement | null>(null)
const html = computed(() =>
  renderMarkdown(props.source || '', { citationCount: props.citationCount || 0 }),
)

let timer: number | undefined

function scheduleRender() {
  window.clearTimeout(timer)
  timer = window.setTimeout(() => {
    if (root.value) void renderMermaidIn(root.value)
  }, 30)
}

watch(
  () => theme.mode,
  async () => {
    await nextTick()
    if (root.value) void refreshMermaidIn(root.value)
  },
)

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
