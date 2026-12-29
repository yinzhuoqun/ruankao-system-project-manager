<script setup lang="ts">
import { useThemeStore } from '@/stores/theme'

const theme = useThemeStore()
</script>

<template>
  <button
    class="theme-toggle"
    type="button"
    :title="theme.isDark ? '切换到浅色模式' : '切换到深色模式'"
    :aria-label="theme.isDark ? '切换到浅色模式' : '切换到深色模式'"
    @click="theme.toggle()"
  >
    <el-icon :size="17">
      <Sunny v-if="theme.isDark" />
      <Moon v-else />
    </el-icon>
  </button>
</template>
