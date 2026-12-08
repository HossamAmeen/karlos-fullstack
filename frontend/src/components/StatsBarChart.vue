<script setup lang="ts">
import { computed, ref } from 'vue'

export interface BarPoint {
  /** short label under the bar group */
  label: string
  /** tooltip heading */
  title: string
  invoices: string
  payments: string
  expenses: string
}

const props = defineProps<{ points: BarPoint[]; xTitle: string }>()

// grouped bar chart (SVG), time flows right -> left (RTL)
const W = 720
const H = 280
const PAD = { l: 12, r: 56, t: 14, b: 44 }
const SERIES = [
  { k: 'invoices', name: 'فواتير' },
  { k: 'payments', name: 'مدفوعات' },
  { k: 'expenses', name: 'مصروفات' },
] as const

function niceMax(v: number) {
  if (v <= 0) return 1
  const p = 10 ** Math.floor(Math.log10(v))
  const n = v / p
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p
}
const fmt = (n: number) =>
  n >= 1_000_000 ? `${+(n / 1_000_000).toFixed(1)}M` : n >= 1000 ? `${+(n / 1000).toFixed(1)}k` : String(n)

const hover = ref<number | null>(null)
const chart = computed(() => {
  const s = props.points
  const raw = Math.max(0, ...s.flatMap((x) => [Number(x.invoices), Number(x.payments), Number(x.expenses)]))
  const max = niceMax(raw)
  const h = H - PAD.t - PAD.b
  const innerW = W - PAD.l - PAD.r
  const slot = innerW / Math.max(1, s.length)
  const bw = Math.max(2, Math.min(14, slot / 3.6))
  const xc = (i: number) => W - PAD.r - slot * (i + 0.5)
  const yv = (v: number) => PAD.t + h - (v / max) * h
  const grid = [0, 1, 2, 3, 4].map((i) => ({ y: yv((max / 4) * i), t: fmt((max / 4) * i) }))
  const bars = s.flatMap((x, i) =>
    SERIES.map((d, j) => {
      const v = Number(x[d.k])
      const bh = Math.max(v > 0 ? 2 : 0, (v / max) * h)
      return { k: d.k, i, x: xc(i) + (1 - j) * (bw + 1) - bw / 2, y: PAD.t + h - bh, w: bw, h: bh }
    }),
  )
  const step = Math.max(1, Math.ceil(s.length / 10))
  const labels = s.map((x, i) => ({ i, t: x.label, x: xc(i) })).filter((l) => l.i % step === 0)
  return { bars, labels, grid, slot, xc, s }
})
const tip = computed(() => {
  if (hover.value === null) return null
  const p = props.points[hover.value]
  if (!p) return null
  return { p, left: (chart.value.xc(hover.value) / W) * 100 }
})
// unique gradient ids per chart instance
const uid = Math.random().toString(36).slice(2, 8)
</script>

<template>
  <div class="chart-wrap" @mouseleave="hover = null">
    <svg :viewBox="`0 0 ${W} ${H}`" class="chart" role="img" aria-label="رسم بياني للفواتير والمدفوعات والمصروفات">
      <defs>
        <linearGradient v-for="d in SERIES" :id="`g-${uid}-${d.k}`" :key="d.k" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" :class="['stop-top', d.k]" />
          <stop offset="100%" :class="['stop-bot', d.k]" />
        </linearGradient>
      </defs>
      <g v-for="g in chart.grid" :key="g.y">
        <line :x1="PAD.l" :x2="W - PAD.r" :y1="g.y" :y2="g.y" class="grid" />
        <text :x="W - PAD.r + 8" :y="g.y + 3.5" class="tick" text-anchor="start">{{ g.t }}</text>
      </g>
      <rect
        v-if="hover !== null"
        :x="chart.xc(hover) - chart.slot / 2"
        :y="PAD.t"
        :width="chart.slot"
        :height="H - PAD.t - PAD.b"
        class="hl"
        rx="4"
      />
      <rect
        v-for="(b, i) in chart.bars"
        :key="i"
        :x="b.x" :y="b.y" :width="b.w" :height="b.h"
        :fill="`url(#g-${uid}-${b.k})`"
        rx="2.5"
      />
      <text v-for="l in chart.labels" :key="l.i" :x="l.x" :y="H - PAD.b + 16" class="tick" text-anchor="middle">{{ l.t }}</text>
      <text :x="(W - PAD.r + PAD.l) / 2" :y="H - 6" class="axis-title" text-anchor="middle">{{ xTitle }}</text>
      <text :x="W - 4" :y="PAD.t - 3" class="axis-title" text-anchor="end">المبلغ</text>
      <rect
        v-for="(_, i) in chart.s"
        :key="`h${i}`"
        :x="chart.xc(i) - chart.slot / 2" :y="PAD.t" :width="chart.slot" :height="H - PAD.t - PAD.b"
        fill="transparent"
        @mouseenter="hover = i"
      />
    </svg>
    <div v-if="tip" class="tip" :style="{ left: `${tip.left}%` }">
      <b><bdi>{{ tip.p.title }}</bdi></b>
      <span><i class="dot invoices" /> فواتير: {{ tip.p.invoices }}</span>
      <span><i class="dot payments" /> مدفوعات: {{ tip.p.payments }}</span>
      <span><i class="dot expenses" /> مصروفات: {{ tip.p.expenses }}</span>
    </div>
  </div>
</template>

<style scoped>
.chart-wrap {
  position: relative;
}
.chart {
  width: 100%;
  height: auto;
  display: block;
}
.grid {
  stroke: hsl(var(--border));
  stroke-dasharray: 3 4;
}
.hl {
  fill: hsl(var(--muted-foreground) / 0.08);
}
.tick {
  font-size: 11px;
  fill: hsl(var(--muted-foreground));
}
.axis-title {
  font-size: 11px;
  font-weight: 600;
  fill: hsl(var(--muted-foreground));
}
.dot {
  display: inline-block;
  width: 0.65rem;
  height: 0.65rem;
  border-radius: 50%;
}
.dot.invoices { background: #3b82f6; }
.dot.payments { background: #10b981; }
.dot.expenses { background: #ef4444; }
.stop-top.invoices { stop-color: #60a5fa; }
.stop-bot.invoices { stop-color: #2563eb; }
.stop-top.payments { stop-color: #34d399; }
.stop-bot.payments { stop-color: #059669; }
.stop-top.expenses { stop-color: #f87171; }
.stop-bot.expenses { stop-color: #dc2626; }
.tip {
  position: absolute;
  top: 0;
  transform: translateX(-50%);
  display: grid;
  gap: 0.15rem;
  padding: 0.5rem 0.7rem;
  font-size: 0.8rem;
  background: hsl(var(--card, 0 0% 100%));
  border: 1px solid hsl(var(--border));
  border-radius: 0.6rem;
  box-shadow: 0 6px 20px rgb(0 0 0 / 0.12);
  pointer-events: none;
  white-space: nowrap;
  z-index: 2;
}
</style>
