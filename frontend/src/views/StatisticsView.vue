<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { ApiError } from '@/api/client'
import { getStatistics, type Statistics } from '@/api/statistics'
import StatsBarChart, { type BarPoint } from '@/components/StatsBarChart.vue'
import UiCard from '@/components/ui/UiCard.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiInput from '@/components/ui/UiInput.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const pad = (n: number) => String(n).padStart(2, '0')
const iso = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
const now = new Date()
// default: current month
const dateFrom = ref(iso(new Date(now.getFullYear(), now.getMonth(), 1)))
const dateTo = ref(iso(new Date(now.getFullYear(), now.getMonth() + 1, 0)))

// range actually applied (server normalizes empty / reversed dates)
const range = computed(() => ({
  from: stats.value?.period.date_from ?? dateFrom.value,
  to: stats.value?.period.date_to ?? dateTo.value,
}))

function resetToMonth() {
  dateFrom.value = iso(new Date(now.getFullYear(), now.getMonth(), 1))
  dateTo.value = iso(new Date(now.getFullYear(), now.getMonth() + 1, 0))
}

const stats = ref<Statistics | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    stats.value = await getStatistics({ date_from: dateFrom.value, date_to: dateTo.value })
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      auth.logout()
      await router.push({ name: 'login' })
      return
    }
    error.value = 'تعذر تحميل الإحصائيات.'
  } finally {
    loading.value = false
  }
}

onMounted(() => void load())
watch([dateFrom, dateTo], () => void load())

const todayCards = computed<Card[]>(() => {
  const t = stats.value?.today
  if (!t) return []
  return [
    { key: 't-pay', label: 'مدفوعات اليوم', value: t.payments, icon: 'M3 7h18v12H3z M3 11h18 M7 15h3', tone: 'green' },
    { key: 't-exp', label: 'مصروفات اليوم', value: t.expenses, icon: 'M12 3v18 M16 7H10a3 3 0 0 0 0 6h4a3 3 0 0 1 0 6H8', tone: 'red' },
    { key: 't-cash', label: 'فلوس الخزنة اليوم', value: t.cash, icon: 'M4 8h16v12H4z M8 8V5h8v3 M12 12v4', tone: 'violet', negative: Number(t.cash) < 0 },
  ]
})

const period = computed(() => stats.value?.period ?? null)

interface Card {
  key: string
  label: string
  value: string
  icon: string
  tone: string
  negative?: boolean
}
const cards = computed<Card[]>(() => {
  const p = period.value
  if (!p) return []
  return [
    { key: 'invoices', label: 'الفواتير', value: p.invoices, icon: 'M7 3h8l4 4v14H7z M15 3v4h4 M10 12h6 M10 16h6', tone: 'blue' },
    { key: 'payments', label: 'المدفوعات', value: p.payments, icon: 'M3 7h18v12H3z M3 11h18 M7 15h3', tone: 'green' },
    { key: 'expenses', label: 'المصروفات', value: p.expenses, icon: 'M12 3v18 M16 7H10a3 3 0 0 0 0 6h4a3 3 0 0 1 0 6H8', tone: 'red' },
    { key: 'profit', label: 'الربح', value: p.profit, icon: 'M3 17l6-6 4 4 8-8 M15 7h6v6', tone: 'violet', negative: Number(p.profit) < 0 },
  ]
})

const SERIES = [
  { k: 'invoices', name: 'فواتير' },
  { k: 'payments', name: 'مدفوعات' },
  { k: 'expenses', name: 'مصروفات' },
] as const

const xTitle = computed(() => (period.value?.group === 'month' ? 'الشهر' : 'يوم الشهر'))
const points = computed<BarPoint[]>(() =>
  (period.value?.series ?? []).map((x) => ({
    label: period.value?.group === 'month' ? x.date.slice(5, 7) : x.date.slice(8),
    title: x.date,
    invoices: x.invoices,
    payments: x.payments,
    expenses: x.expenses,
  })),
)

// weekly: 7-day blocks starting at the range start (from the server)
const short = (d: string) => `${d.slice(8)}/${d.slice(5, 7)}`
const weeks = computed(() => period.value?.weekly ?? [])
const weekPoints = computed<BarPoint[]>(() =>
  weeks.value.map((w) => ({
    label: `أ${w.week}`,
    title: `الأسبوع ${w.week}: ${short(w.date_from)} – ${short(w.date_to)}`,
    invoices: w.invoices,
    payments: w.payments,
    expenses: w.expenses,
  })),
)
const net = (w: { payments: string; expenses: string }) =>
  (Number(w.payments) - Number(w.expenses)).toFixed(2)
</script>

<template>
  <section class="page">
    <header class="head">
      <div>
        <h1>الإحصائيات</h1>
        <p class="muted">الفواتير = الفواتير المؤكدة. الربح = الفواتير − المصروفات.</p>
      </div>
      <div class="filters">
        <label>
          <span>من</span>
          <UiInput v-model="dateFrom" type="date" />
        </label>
        <label>
          <span>إلى</span>
          <UiInput v-model="dateTo" type="date" />
        </label>
        <UiButton variant="outline" type="button" @click="resetToMonth">الشهر الحالي</UiButton>
      </div>
    </header>

    <p v-if="loading && !stats" class="muted">جارٍ التحميل…</p>
    <p v-else-if="error" class="ui-error">{{ error }}</p>

    <template v-else-if="stats">
      <h2 class="sub-title">اليوم <span dir="ltr" class="muted">{{ stats.today.date }}</span></h2>
      <div class="stats three">
        <UiCard v-for="c in todayCards" :key="c.key">
          <div class="box">
            <span class="icon" :data-tone="c.tone">
              <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path :d="c.icon" />
              </svg>
            </span>
            <div>
              <p class="stat-label">{{ c.label }}</p>
              <p class="stat-value" :data-negative="c.negative">{{ c.value }}</p>
              <p class="stat-sub">اليوم: <bdi>{{ stats.today.date }}</bdi></p>
            </div>
          </div>
        </UiCard>
      </div>

      <h2 class="sub-title">الفترة المحددة</h2>
      <div class="stats" :class="{ dim: loading }">
        <UiCard v-for="c in cards" :key="c.key">
          <div class="box">
            <span class="icon" :data-tone="c.tone">
              <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path :d="c.icon" />
              </svg>
            </span>
            <div>
              <p class="stat-label">{{ c.label }}</p>
              <p class="stat-value" :data-negative="c.negative">{{ c.value }}</p>
              <p class="stat-sub">من <bdi>{{ range.from }}</bdi> إلى <bdi>{{ range.to }}</bdi></p>
            </div>
          </div>
        </UiCard>
      </div>

      <UiCard>
        <div class="chart-head">
          <div>
            <strong>الحركة خلال الفترة</strong>
            <p class="muted small">
              من <bdi>{{ range.from }}</bdi> إلى <bdi>{{ range.to }}</bdi>
            </p>
          </div>
          <span class="legend">
            <span v-for="d in SERIES" :key="d.k" class="chip"><i :class="['dot', d.k]" /> {{ d.name }}</span>
          </span>
        </div>

        <StatsBarChart :points="points" :x-title="xTitle" />

        <ul class="explain">
          <li><b>المحور الأفقي (السفلي):</b> الزمن — {{ xTitle }}، ويتحرك من اليمين إلى اليسار.</li>
          <li><b>المحور الرأسي (الجانبي):</b> المبلغ بالجنيه (k = ألف، M = مليون).</li>
          <li><b>الأعمدة:</b> كل مجموعة = فواتير مؤكدة، مدفوعات مستلمة، مصروفات في نفس الفترة. مرّر الماوس لرؤية القيم.</li>
        </ul>
      </UiCard>

      <UiCard v-if="weeks.length">
        <div class="chart-head">
          <div>
            <strong>الحركة الأسبوعية</strong>
            <p class="muted small">
              كل أسبوع = 7 أيام تبدأ من <bdi>{{ range.from }}</bdi>
            </p>
          </div>
          <span class="legend">
            <span v-for="d in SERIES" :key="d.k" class="chip"><i :class="['dot', d.k]" /> {{ d.name }}</span>
          </span>
        </div>

        <StatsBarChart :points="weekPoints" x-title="الأسبوع" />

        <div class="table-wrap">
          <table class="weeks">
            <thead>
              <tr>
                <th>الأسبوع</th>
                <th>من</th>
                <th>إلى</th>
                <th>فواتير</th>
                <th>مدفوعات</th>
                <th>مصروفات</th>
                <th>صافي الخزنة</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="w in weeks" :key="w.week">
                <td>{{ w.week }}</td>
                <td><bdi>{{ w.date_from }}</bdi></td>
                <td><bdi>{{ w.date_to }}</bdi></td>
                <td>{{ w.invoices }}</td>
                <td>{{ w.payments }}</td>
                <td>{{ w.expenses }}</td>
                <td :data-negative="Number(net(w)) < 0">{{ net(w) }}</td>
              </tr>
            </tbody>
            <tfoot>
              <tr>
                <td colspan="3">الإجمالي</td>
                <td>{{ period?.invoices }}</td>
                <td>{{ period?.payments }}</td>
                <td>{{ period?.expenses }}</td>
                <td :data-negative="Number(net(period!)) < 0">{{ net(period!) }}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </UiCard>

      <h2 class="sub-title">إجماليات عامة</h2>
      <div class="stats">
        <UiCard>
          <p class="stat-label">إجمالي الفواتير</p>
          <p class="stat-value">{{ stats.total_invoices }}</p>
        </UiCard>
        <UiCard>
          <p class="stat-label">إجمالي المصروفات</p>
          <p class="stat-value">{{ stats.total_expenses }}</p>
        </UiCard>
      </div>
    </template>
  </section>
</template>

<style scoped>
.page {
  display: grid;
  gap: 1rem;
}
.head {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  justify-content: space-between;
  align-items: flex-end;
}
.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  align-items: flex-end;
}
.filters label {
  display: grid;
  gap: 0.25rem;
  font-size: 0.85rem;
  color: hsl(var(--muted-foreground));
}
h1 {
  margin: 0;
  font-size: 1.5rem;
}
.sub-title {
  margin: 0.5rem 0 0;
  font-size: 1.05rem;
}
.muted {
  color: hsl(var(--muted-foreground));
  margin: 0.35rem 0 0;
}
.stats {
  display: grid;
  gap: 0.75rem;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.stats.dim {
  opacity: 0.6;
}
.stats.three {
  grid-template-columns: repeat(1, minmax(0, 1fr));
}
@media (min-width: 900px) {
  .stats.three {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .stats {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
.box {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  align-items: flex-start;
}
.icon {
  display: grid;
  place-items: center;
  width: 2.75rem;
  height: 2.75rem;
  border-radius: 0.75rem;
  flex: none;
}
.icon[data-tone='blue'] { background: #3b82f620; color: #3b82f6; }
.icon[data-tone='green'] { background: #10b98120; color: #10b981; }
.icon[data-tone='red'] { background: #ef444420; color: #ef4444; }
.icon[data-tone='violet'] { background: #8b5cf620; color: #8b5cf6; }
.stat-label {
  margin: 0;
  color: hsl(var(--muted-foreground));
  font-size: 0.9rem;
}
.stat-value {
  margin: 0.2rem 0 0;
  font-size: 1.3rem;
  font-weight: 700;
}
.stat-value[data-negative='true'] {
  color: hsl(var(--destructive));
}
@media (max-width: 640px) {
  .box {
    flex-direction: row;
    align-items: center;
    gap: 0.75rem;
  }
  .stats.three {
    grid-template-columns: repeat(1, minmax(0, 1fr));
  }
}
.stat-sub {
  margin: 0.25rem 0 0;
  color: hsl(var(--muted-foreground));
  font-size: 0.72rem;
  white-space: nowrap;
  direction: rtl;
  text-align: right;
}
.chart-head {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 0.5rem;
}
.legend {
  font-size: 0.85rem;
  color: hsl(var(--muted-foreground));
  display: flex;
  gap: 0.5rem;
  align-items: center;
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
.chip {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.15rem 0.6rem;
  border-radius: 999px;
  background: hsl(var(--muted, 0 0% 96%));
}
.small {
  font-size: 0.8rem;
  margin: 0.2rem 0 0;
}
.table-wrap {
  overflow-x: auto;
  margin-top: 0.75rem;
}
.weeks {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
  white-space: nowrap;
}
.weeks th,
.weeks td {
  padding: 0.45rem 0.6rem;
  text-align: right;
  border-bottom: 1px solid hsl(var(--border));
}
.weeks th {
  color: hsl(var(--muted-foreground));
  font-weight: 600;
}
.weeks tfoot td {
  font-weight: 700;
  border-bottom: none;
}
.weeks td[data-negative='true'] {
  color: hsl(var(--destructive));
}
.explain {
  margin: 0.75rem 0 0;
  padding: 0 1.1rem 0 0;
  display: grid;
  gap: 0.3rem;
  font-size: 0.85rem;
  color: hsl(var(--muted-foreground));
}
</style>
