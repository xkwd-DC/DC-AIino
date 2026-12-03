<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchObservations, type Observation } from '@/api/provincialObservations'
import ProvincialYieldMap from '@/components/ProvincialYieldMap.vue'
import ProvincialYieldHistory from '@/components/ProvincialYieldHistory.vue'

const route = useRoute()
const router = useRouter()
const rows = ref<Observation[]>([])
const sampleHeading = ref<HTMLHeadingElement | null>(null)
const status = ref<'loading' | 'ready' | 'error'>('loading')
const error = ref('')
const controller = new AbortController()
const riskMode = computed(() => route.name === 'production-risk')
const years = computed(() => [...new Set(rows.value.map(r => r.year))].sort((a, b) => b - a))
const provinces = computed(() => [...new Map(rows.value.map(r => [r.province_code, r.province])).entries()])
const range = computed<[number, number]>(() => {
  const values = rows.value.map(r => r.yield_kg_ha)
  return [Math.floor(Math.min(...values) / 1000) * 1000, Math.ceil(Math.max(...values) / 1000) * 1000]
})
const code = computed(() => {
  const requested = Number(route.query.province)
  return provinces.value.some(([p]) => p === requested) ? requested : 140000
})
const year = computed(() => years.value.includes(Number(route.query.year)) ? Number(route.query.year) : years.value[0]!)
const annual = computed(() => rows.value.filter(r => r.year === year.value))
const history = computed(() => rows.value.filter(r => r.province_code === code.value))
const selected = computed(() => history.value.find(r => r.year === year.value))
const priorRows = computed(() => new Map(rows.value
  .filter(r => r.year === year.value - 1 && r.arithmetic_consistent && r.yield_kg_ha > 0)
  .map(r => [r.province_code, r])))
const changes = computed(() => {
  const values = new Map<number, number>()
  // Keep the same statistical revision boundary as the official yield history.
  if (year.value === 2018) return values
  for (const row of annual.value) {
    const prior = priorRows.value.get(row.province_code)
    if (row.arithmetic_consistent && prior) {
      values.set(row.province_code, (row.yield_kg_ha - prior.yield_kg_ha) / prior.yield_kg_ha * 100)
    }
  }
  return values
})
const declines = computed(() => annual.value
  .filter(r => (changes.value.get(r.province_code) ?? 0) < 0)
  .sort((a, b) => changes.value.get(a.province_code)! - changes.value.get(b.province_code)!))
const selectedChange = computed(() => changes.value.get(code.value))
const sampleQuery = computed(() => ({ province: code.value, year: year.value }))
const format = (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
const formatChange = (v: number) => (v > 0 ? '+' : '') + format(v) + '%'

function select(province: number, nextYear: number) {
  return router.replace({ path: route.path, query: { ...route.query, province: String(province), year: String(nextYear) } })
}
async function inspectDecline(province: number) {
  await select(province, year.value)
  sampleHeading.value?.scrollIntoView({ block: 'center' })
  sampleHeading.value?.focus({ preventScroll: true })
}
async function load() {
  status.value = 'loading'
  try {
    const data = await fetchObservations(controller.signal)
    if (controller.signal.aborted) return
    if (!data.rows?.length) throw new Error('没有可用的省年公告记录')
    rows.value = data.rows
    if (route.query.province !== String(code.value) || route.query.year !== String(year.value)) {
      await select(code.value, year.value)
    }
    status.value = 'ready'
  } catch (e) {
    if (controller.signal.aborted) return
    error.value = e instanceof Error ? e.message : '省年记录加载失败'
    status.value = 'error'
  }
}
onMounted(load)
onBeforeUnmount(() => controller.abort())
</script>

<template>
  <div class="atlas">
    <header class="page-title">
      <div>
        <h2>{{ riskMode ? '粮食生产风险分析' : '省级粮食单产时空查询' }}</h2>
        <p v-if="riskMode">按年筛查单产下滑的省份，再查看历史走势和对应的气候模型贡献。</p>
        <p v-else>按年份比较各省公告单产，选择省份查看历史曲线和原始公告。</p>
      </div>
      <RouterLink to="/county-risk" class="county-link">查询县级气候贡献 →</RouterLink>
    </header>
    <p v-if="status === 'loading'" role="status" class="state">正在读取省年公告记录…</p>
    <div v-else-if="status === 'error'" role="alert" class="state">
      省年记录暂时无法读取。{{ error }} <button @click="load">重新加载</button>
    </div>
    <template v-else-if="selected">
      <div class="query-controls">
        <label>年份
          <select aria-label="年份" :value="year" @change="select(code, Number(($event.target as HTMLSelectElement).value))">
            <option v-for="y in years" :key="y" :value="y">{{ y }} 年</option>
          </select>
        </label>
        <label>省份
          <select aria-label="省份" :value="code" @change="select(Number(($event.target as HTMLSelectElement).value), year)">
            <option v-for="[p, name] in provinces" :key="p" :value="p">{{ name }}</option>
          </select>
        </label>
        <label v-if="riskMode" class="year-slider">沿时间轴浏览
          <input type="range" :min="years[years.length - 1]" :max="years[0]" step="1"
            :value="year" :aria-valuetext="year + ' 年'"
            @input="select(code, Number(($event.target as HTMLInputElement).value))">
        </label>
        <span>国家统计局粮食产量公告 · {{ years[years.length - 1] }}–{{ years[0] }} · {{ provinces.length }} 个省级行政区</span>
      </div>
      <div class="panels">
        <section class="sheet distribution" aria-labelledby="distribution-title">
          <header class="section-head">
            <h3 id="distribution-title">{{ year }} 年{{ riskMode ? '单产下滑分布' : '单产分布' }}</h3>
            <span v-if="riskMode">{{ declines.length }} 个省份下降 · {{ changes.size }} 个省份可比较</span>
            <span v-else>kg/ha</span>
          </header>
          <ProvincialYieldMap :rows="annual" :selected="code" :range="range"
            :changes="riskMode ? changes : undefined" @select="select($event, year)" />
          <p v-if="riskMode" class="caption">
            以同省上年公告单产为基准，变化率为（当年 − 上年）÷ 上年 × 100%。用于回顾已发生的下滑，成因需结合其他证据复核。
          </p>
        </section>
        <section class="sheet sample" aria-labelledby="observation-title">
          <header class="section-head">
            <h3 id="observation-title" ref="sampleHeading" tabindex="-1">{{ selected.province }}</h3>
            <a :href="selected.source_url" target="_blank" rel="noopener noreferrer">{{ year }} 年公告 ↗</a>
          </header>
          <template v-if="riskMode">
            <p class="reading-label">较上年单产变化</p>
            <p v-if="selectedChange !== undefined" class="reading" aria-live="polite">
              <strong>{{ formatChange(selectedChange) }}</strong>
            </p>
            <p v-else class="flag" role="note">{{ year === 2018
              ? '2018 年跨统计修订断点，暂停同比。'
              : '缺少可比较的相邻年度公告数据。' }}</p>
          </template>
          <p class="reading-label">公告粮食单产</p>
          <p class="reading" aria-live="polite"><strong>{{ format(selected.yield_kg_ha) }}</strong> kg/ha</p>
          <dl class="quantities">
            <div v-if="riskMode && selectedChange !== undefined"><dt>上年公告单产</dt><dd>{{ format(priorRows.get(code)!.yield_kg_ha) }} kg/ha</dd></div>
            <div><dt>粮食播种面积</dt><dd>{{ format(selected.grain_area_kha) }} 千公顷</dd></div>
            <div><dt>粮食总产量</dt><dd>{{ format(selected.grain_production_10kt) }} 万吨</dd></div>
          </dl>
          <p v-if="!selected.arithmetic_consistent" class="flag" role="note">该公告的播种面积、总产量和单产在舍入区间内不相容。此处保留公告原值，模型训练及历史特征已排除此条。</p>
          <div class="trend-head"><h4>历年公告单产</h4><span>kg/ha</span></div>
          <ProvincialYieldHistory :history="history" :year="year" />
          <p class="caption">2018 年前后涉及统计修订，曲线在此分段。各点取当年公告的首次发布值。</p>
          <div v-if="selected.diagnosable" class="sample-links">
            <RouterLink :to="{ path: '/shap', query: sampleQuery }" class="diagnose">查看该省年的模型贡献 →</RouterLink>
            <RouterLink :to="{ path: '/scenario', query: sampleQuery }" class="diagnose">模拟该省年的气候情景 →</RouterLink>
          </div>
          <p v-else class="caption support">可查询该年度公告。模型诊断覆盖 2021–2023 年。</p>
        </section>
      </div>
      <details v-if="riskMode && declines.length" class="records" open>
        <summary>{{ year }} 年单产下滑清单（{{ declines.length }} 个省份）</summary>
        <div class="table-wrap" role="region" aria-label="单产下滑清单" tabindex="0">
          <table>
            <thead><tr><th scope="col">省份</th><th scope="col">较上年变化</th><th scope="col">当年单产 (kg/ha)</th><th scope="col">上年单产 (kg/ha)</th></tr></thead>
            <tbody><tr v-for="r in declines" :key="r.province_code">
              <th scope="row"><button class="province-link" @click="inspectDecline(r.province_code)">{{ r.province }}</button></th>
              <td>{{ formatChange(changes.get(r.province_code)!) }}</td><td>{{ format(r.yield_kg_ha) }}</td>
              <td>{{ format(priorRows.get(r.province_code)!.yield_kg_ha) }}</td>
            </tr></tbody>
          </table>
        </div>
      </details>
      <details class="records">
        <summary>{{ selected.province }}历年数据表（{{ history.length }} 条）</summary>
        <div class="table-wrap" role="region" aria-label="历年公告数据" tabindex="0">
          <table>
            <thead><tr><th scope="col">年份</th><th scope="col">单产 (kg/ha)</th><th scope="col">面积 (千公顷)</th><th scope="col">总产量 (万吨)</th><th scope="col">算术核对</th><th scope="col">出处</th></tr></thead>
            <tbody><tr v-for="r in history" :key="r.year">
              <th scope="row">{{ r.year }}</th><td>{{ format(r.yield_kg_ha) }}</td><td>{{ format(r.grain_area_kha) }}</td><td>{{ format(r.grain_production_10kt) }}</td>
              <td>{{ r.arithmetic_consistent ? '相符' : '存疑，训练排除' }}</td><td><a :href="r.source_url" target="_blank" rel="noopener noreferrer">{{ r.year }} 年公告</a></td>
            </tr></tbody>
          </table>
        </div>
      </details>
    </template>
  </div>
</template>

<style scoped>
.atlas { --ink: #203d32; --muted: #4e6458; --rule: #d6dfd5; max-width: 1360px; margin: auto; padding: 24px clamp(14px, 3vw, 40px) 48px; }
.page-title, .query-controls, .section-head, .trend-head { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
.page-title, .section-head, .trend-head { justify-content: space-between; }
.page-title { align-items: flex-end; padding-bottom: 18px; }
.page-title h2 { font-family: var(--font-serif); font-size: clamp(24px, 2.3vw, 34px); line-height: 1.4; }
.page-title p { color: var(--text-2); margin-top: 4px; }
.county-link, .records a { color: var(--green-bright); text-decoration: underline; text-underline-offset: 3px; }
.province-link { color: var(--green-bright); text-decoration: underline; cursor: pointer; }
.query-controls { border-top: 1px solid var(--border-strong); padding: 16px 0; column-gap: 20px; }
.query-controls label { display: inline-flex; align-items: center; gap: 8px; }
.query-controls select { font: inherit; color: var(--text); background: var(--bg-card); padding: 5px 8px; border: 1px solid var(--border-strong); border-radius: var(--r-md); }
.year-slider input { width: min(112px, 40vw); min-height: 32px; accent-color: var(--green-bright); }
.query-controls span { margin-left: auto; font-size: 12px; color: var(--text-2); }
.panels { display: grid; grid-template-columns: minmax(0, 1.45fr) minmax(0, 1fr); gap: 16px; align-items: stretch; }
.sheet { min-width: 0; padding: clamp(14px, 2vw, 26px); color: var(--ink); background: #f8f9f1; border-radius: var(--r-xl); }
.sample { background: #fffef8; }
.section-head { border-bottom: 1px solid var(--rule); padding-bottom: 10px; }
.section-head h3 { font-family: var(--font-serif); font-size: 20px; }
.section-head span, .trend-head span, .reading-label, .caption { font-size: 12px; color: var(--muted); }
.section-head a, .diagnose { color: #165d44; text-decoration: underline; text-underline-offset: 3px; }
.reading-label { margin-top: 14px; }
.reading { color: var(--muted); line-height: 1.3; }
.reading strong { color: var(--ink); font-size: clamp(30px, 3.1vw, 44px); font-variant-numeric: tabular-nums; }
.quantities { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 12px; padding: 10px 0 14px; border-bottom: 1px solid var(--rule); }
.quantities dt { font-size: 12px; color: var(--muted); }
.quantities dd { font-variant-numeric: tabular-nums; }
.trend-head { padding: 12px 0 5px; }
.trend-head h4 { font-size: 15px; }
.flag { margin: 10px 0; border-left: 3px solid #a46b1e; padding: 6px 10px; color: #714c14; background: #fcf0d8; }
.diagnose { display: inline-block; font-weight: 600; margin-top: 12px; }
.sample-links { display: flex; flex-wrap: wrap; column-gap: 18px; }
.support { margin-top: 12px; }
.records { margin-top: 14px; border: 1px solid var(--border-strong); border-radius: var(--r-lg); }
summary { padding: 10px 16px; cursor: pointer; }
.table-wrap { overflow: auto; }
table { width: 100%; border-collapse: collapse; font-size: 13px; white-space: nowrap; }
th, td { text-align: right; padding: 6px 12px; border-top: 1px solid var(--border-strong); font-variant-numeric: tabular-nums; }
.state { padding: 32px 0; }
.state button { color: var(--green-bright); text-decoration: underline; }
.sheet :focus-visible { outline-color: #486743; }
@media (max-width: 820px) {
  .panels { grid-template-columns: minmax(0, 1fr); }
  .query-controls span { margin-left: 0; width: 100%; }
}
</style>
