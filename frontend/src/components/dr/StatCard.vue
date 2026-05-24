<template>
  <div class="stat-card card">
    <div class="stat-icon-wrap" :style="{ background: bgColor }">
      <svg viewBox="0 0 20 20" fill="none" v-html="icon" :style="{ color: fgColor }" />
    </div>
    <div class="stat-body">
      <div class="stat-value" :style="{ color: fgColor }">{{ value }}</div>
      <div class="stat-label">{{ label }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  label: string
  value: number | string
  color: 'info' | 'success' | 'warning' | 'danger' | 'muted' | 'primary'
  icon: string
}>()

const PALETTE: Record<string, { fg: string; bg: string }> = {
  info:    { fg: 'var(--color-info)',    bg: 'var(--color-info-bg)' },
  success: { fg: 'var(--color-success)', bg: 'var(--color-success-bg)' },
  warning: { fg: 'var(--color-warning)', bg: 'var(--color-warning-bg)' },
  danger:  { fg: 'var(--color-danger)',  bg: 'var(--color-danger-bg)' },
  muted:   { fg: 'var(--color-text-muted)', bg: 'var(--color-surface-2)' },
  primary: { fg: '#4f6ef5',              bg: '#eef2ff' },
}

const fgColor = computed(() => PALETTE[props.color].fg)
const bgColor = computed(() => PALETTE[props.color].bg)
</script>

<style scoped>
.stat-card { display:flex; align-items:center; gap:12px; padding:14px; }
.stat-icon-wrap { width:38px; height:38px; border-radius:8px; display:flex; align-items:center; justify-content:center; flex-shrink:0; }
.stat-icon-wrap svg { width:18px; height:18px; }
.stat-body { display:flex; flex-direction:column; min-width:0; }
.stat-value { font-size:20px; font-weight:700; line-height:1.1; color:var(--color-text); }
.stat-label { font-size:11px; color:var(--color-text-muted); margin-top:2px; text-transform:uppercase; letter-spacing:0.04em; }
</style>
