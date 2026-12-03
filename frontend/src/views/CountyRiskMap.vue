<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  fetchCounties,
  fetchCountyAttribution,
  fetchCountyHistory,
  fetchCountyStandard,
  fetchCountySummary,
  type CountyAttribution,
  type CountyHistoryEntry,
  type CountyRow,
  type CountyStandard,
  type CountySummary,
  type UnitFilter,
} from '@/api/county'
import CountyMap from '@/components/county/CountyMap.vue'
import CountyDetail from '@/components/county/CountyDetail.vue'
import GranularityLadder from '@/components/county/GranularityLadder.vue'

const RISK_LABELS = ['偏高', '略高', '居中', '略低', '偏低']

const summary = ref<CountySummary | null>(null)
const standard = ref<CountyStandard | null>(null)
const standardError = ref<string | null>(null)
const standardLoading = ref(true)

const rows = ref<CountyRow[]>([])
const rowsLoading = ref(false)
const rowsError = ref<string | null>(null)

const route = useRoute()
const router = useRouter()
const defaultYear = computed(() => {
  const available = summary.value?.year_coverage ?? []
  const withTruth = available.filter(c => c.truth > 0)
  return withTruth[withTruth.length - 1]?.year ?? available[available.length - 1]?.year ?? null
})
const year = computed(() => {
  const requested = Number(route.query.year)
  return summary.value?.years.includes(requested) ? requested : defaultYear.value
})
const unit = computed<UnitFilter>(() => route.query.unit === 'farm' ? 'farm' : 'all')
const province = computed(() => typeof route.query.region === 'string' ? route.query.region : '')
const countyOptions = computed(() => [...rows.value].sort((a, b) => a.county_code - b.county_code))
const selectedCode = computed(() => {
  const requested = Number(route.query.county)
  return rows.value.find(row => row.county_code === requested)?.county_code ?? top10.value[0]?.county_code ?? null
})

function filterBy(key: string, value: string) {
  const query = { ...route.query, [key]: value || undefined }
  if (key === 'region' || key === 'unit') delete query.county
  void router.replace({ path: '/county-risk', query })
}
const historySeries = ref<CountyHistoryEntry[]>([])
const historyMeta = ref<Awaited<ReturnType<typeof fetchCountyHistory>>['county'] | null>(null)
const detailLoading = ref(false)
const detailError = ref<string | null>(null)
const attribution = ref<CountyAttribution | null>(null)

const years = computed(() => summary.value?.years ?? [])
const provinces = computed(() => summary.value?.provinces ?? [])
const yearMin = computed(() => years.value[0] ?? 2012)
const yearMax = computed(() => years.value[years.value.length - 1] ?? 2023)

const sliderFillPct = computed(() => {
  if (year.value == null || yearMax.value === yearMin.value) return 100
  return ((year.value - yearMin.value) / (yearMax.value - yearMin.value)) * 100
})

/** 高风险县 Top 10:风险等级降序 + 年内分位升序。同时充当地图的文字替代。 */
const top10 = computed(() =>
  [...rows.value]
    .sort((a, b) => b.risk_level - a.risk_level || a.risk_pct - b.risk_pct)
    .slice(0, 10),
)

const levelCounts = computed(() => {
  const counts = [0, 0, 0, 0, 0]
  for (const r of rows.value) counts[r.risk_level - 1] += 1
  return counts
})

const scopeText = computed(() => {
  const s = summary.value
  if (!s) return ''
  const shown = rows.value.length
  return `当前显示 ${shown} 个县级单元 · 全库 ${s.panel_counties} 个单元，${s.panel_rows} 条县年记录，其中 ${s.scored_rows} 条有模型输出`
})

/** 覆盖率来自当前库，按所选年份披露。 */
const coverage = computed(() => {
  if (year.value == null || !summary.value) return null
  return summary.value.year_coverage.find((c) => c.year === year.value) ?? null
})

const coverageNote = computed(() => {
  const c = coverage.value
  const scored = c?.scored ?? 0
  const truth = c?.truth ?? 0
  if (scored === 0) return { level: 'warn' as const, text: '该年暂无模型输出' }
  if (truth === 0) {
    return {
      level: 'warn' as const,
      text: `${year.value} 年全部已评分县年均缺少产量观测，本页展示模型外推的气候贡献。`,
    }
  }
  const pct = Math.round((truth / scored) * 100)
  return { level: 'ok' as const, text: `该年全部已评分县年中有产量观测 ${truth} / ${scored} 条（${pct}%）` }
})

let listRequest = 0
async function loadRows() {
  if (year.value == null) return
  const id = ++listRequest
  rowsLoading.value = true
  rowsError.value = null
  rows.value = []
  try {
    const data = await fetchCounties({ year: year.value, unit: unit.value, province: province.value || undefined })
    if (listRequest === id) rows.value = data.rows
  } catch (e) {
    if (listRequest === id) rowsError.value = e instanceof Error ? e.message : '县级面板加载失败'
  } finally {
    if (listRequest === id) rowsLoading.value = false
  }
}

async function loadSummary() {
  rowsError.value = null
  try {
    summary.value = await fetchCountySummary()
  } catch (e) {
    rowsError.value = e instanceof Error ? e.message : '县级面板元信息读取失败'
  }
}

function exportCounty() {
  if (!historyMeta.value || !attribution.value || year.value === null) return
  const result = {
    data_version: summary.value?.meta.data_version,
    year: year.value,
    county: historyMeta.value,
    history: historySeries.value,
    attribution: attribution.value,
    risk_index_definition: summary.value?.risk_index_definition,
    model_scope: summary.value?.meta.model_scope_note,
  }
  const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `county-${selectedCode.value}-${year.value}.json`
  link.click()
  URL.revokeObjectURL(url)
}

function selectCounty(code: number) {
  filterBy('county', String(code))
}

onMounted(() => {
  void loadSummary()
  fetchCountyStandard()
    .then(d => { standard.value = d })
    .catch((e: unknown) => {
      standardError.value = e instanceof Error ? e.message : '口径表读取失败'
    })
    .finally(() => { standardLoading.value = false })
})

watch([year, unit, province], loadRows)
watch(selectedCode, async (code, _old, onCleanup) => {
  let active = true
  onCleanup(() => { active = false })
  detailError.value = null
  historyMeta.value = null
  historySeries.value = []
  detailLoading.value = code !== null
  if (code === null) return
  try {
    const data = await fetchCountyHistory(code)
    if (!active) return
    historyMeta.value = data.county
    historySeries.value = data.series
  } catch (e) {
    if (active) detailError.value = e instanceof Error ? e.message : '该县数据读取失败'
  } finally {
    if (active) detailLoading.value = false
  }
})
const attributionError = ref('')
watch([selectedCode, year], async ([code, y], _old, onCleanup) => {
  let active = true
  onCleanup(() => { active = false })
  attribution.value = null
  attributionError.value = ''
  if (code === null || y === null) return
  try {
    const data = await fetchCountyAttribution(code, y)
    if (active) attribution.value = data
  } catch (e) {
    if (active) attributionError.value = e instanceof Error ? e.message : '模型贡献读取失败'
  }
})
</script>

<template>
  <section class="page">
    <header class="page-head">
      <div class="eyebrow">县级 v7 · 2012—2023</div>
      <h2>县级气候查询</h2>
      <p class="lead">
        按年份和省份查看各县的气候贡献。地图按当年各县相对自身历年平均的偏离分为五档，可点选查看该县的产量记录与模型贡献。
      </p>
    </header>

    <div v-if="rowsError" class="page-banner" role="alert" aria-live="assertive">
      <span class="banner-icon" aria-hidden="true">⚠</span>
      <div class="banner-text">
        <b>{{ rowsError }}</b>
        <button type="button" class="banner-retry" @click="summary ? loadRows() : loadSummary()">重新加载</button>
      </div>
    </div>

    <div class="toolbar">
      <div class="tool-group">
        <div class="tool-label" id="year-label">年份</div>
        <div class="slider-wrap">
          <div class="slider-track" aria-hidden="true">
            <div class="slider-fill" :style="{ width: sliderFillPct + '%' }"></div>
          </div>
          <input
            :value="year ?? yearMax" @input="filterBy('year', ($event.target as HTMLInputElement).value)"
            type="range"
            class="native-range"
            :min="yearMin"
            :max="yearMax"
            step="1"
            aria-labelledby="year-label"
            :aria-valuemin="yearMin"
            :aria-valuemax="yearMax"
            :aria-valuenow="year ?? yearMax"
            :aria-valuetext="`${year ?? yearMax} 年`"
          />
        </div>
        <output class="year-out mono">{{ year ?? '—' }}</output>
      </div>

      <div class="tool-group">
        <label class="tool-label" for="unit-select">单元口径</label>
        <select id="unit-select" :value="unit" @change="filterBy('unit', ($event.target as HTMLSelectElement).value)" class="select">
          <option value="all">全部单元</option>
          <option value="farm">仅主产单元</option>
        </select>
      </div>

      <div class="tool-group">
        <label class="tool-label" for="province-select">省份</label>
        <select id="province-select" :value="province" @change="filterBy('region', ($event.target as HTMLSelectElement).value)" class="select">
          <option value="">全部</option>
          <option v-for="p in provinces" :key="p.province" :value="p.province">
            {{ p.province }}（{{ p.n }}）
          </option>
        </select>
      </div>

      <div class="tool-group">
        <label class="tool-label" for="county-select">县级单元</label>
        <select id="county-select" class="select" :value="selectedCode" :disabled="!countyOptions.length"
          @change="selectCounty(Number(($event.target as HTMLSelectElement).value))">
          <option v-for="county in countyOptions" :key="county.county_code" :value="county.county_code">{{ county.province }} · {{ county.county }}</option>
        </select>
      </div>

      <button class="select" type="button" :disabled="detailLoading || rowsLoading || !historyMeta || !attribution" @click="exportCounty">导出县级记录</button>
      <p class="scope mono">{{ scopeText }}</p>
    </div>

    <p
      v-if="coverageNote"
      class="coverage"
      :class="coverageNote.level"
      role="status"
      aria-live="polite"
    >
      <span aria-hidden="true">{{ coverageNote.level === 'warn' ? '⚠' : '·' }}</span>
      {{ coverageNote.text }}
    </p>

    <div class="grid">
      <section class="map-panel" aria-labelledby="map-title">
        <div class="panel-head">
          <h3 id="map-title">县级气候贡献偏离分布</h3>
          <span v-if="rowsLoading" class="status" role="status" aria-live="polite">刷新中…</span>
        </div>
        <CountyMap
          :rows="rows"
          :selected-code="selectedCode"
          :loading="rowsLoading"
          :error="rowsError"
          @select="selectCounty"
        />
        <div class="legend" role="list" aria-label="气候贡献相对偏离等级">
          <span
            v-for="(label, i) in RISK_LABELS"
            :key="label"
            class="legend-item"
            role="listitem"
          >
            <i class="swatch" :style="{ background: `var(--risk-${i + 1})` }" aria-hidden="true"></i>
            L{{ i + 1 }} {{ label }}
            <span class="mono">{{ levelCounts[i] }}</span>
          </span>
          <span class="legend-item muted">
            <i class="swatch nodata" aria-hidden="true"></i>无数据
          </span>
        </div>
      </section>

      <CountyDetail
        :meta="historyMeta"
        :series="historySeries"
        :attribution="attribution"
        :attribution-error="attributionError"
        :year="year ?? yearMax"
        :loading="detailLoading"
        :error="detailError"
      />
    </div>

    <section class="top-list" aria-labelledby="county-top-list-desc">
      <h3 id="county-top-list-desc">
        {{ year }} 年气候贡献偏低的十个县级单元
        <span class="mono">（地图的文字替代，可用键盘选择）</span>
      </h3>
      <ol>
        <li v-for="row in top10" :key="row.county_code">
          <button
            type="button"
            class="county-btn"
            :aria-pressed="selectedCode === row.county_code"
            @click="selectCounty(row.county_code)"
          >
            <span class="cname">{{ row.province }} · {{ row.county }}</span>
            <span class="mono">L{{ row.risk_level }} · Δ {{ row.clim_anomaly.toFixed(3) }}</span>
            <span v-if="row.unit_type === 'urban'" class="flag">非主产单元</span>
          </button>
        </li>
      </ol>
      <p v-if="top10.length === 0" class="muted">当前筛选下没有可展示的县。</p>
    </section>

    <GranularityLadder
      :standard="standard"
      :loading="standardLoading"
      :error="standardError"
    />
  </section>
</template>

<style scoped>
.page {
  padding: var(--sp-6) var(--sp-6) var(--sp-8);
  max-width: 1600px;
  margin: 0 auto;
  animation: fadeUp var(--dur-slow) var(--ease-out);
}
.page-head { margin-bottom: var(--sp-5); max-width: 900px; }
.eyebrow {
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: 1.4px;
  color: var(--text-3);
  text-transform: uppercase;
}
h2 {
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 600;
  margin: var(--sp-2) 0 var(--sp-3);
}
.lead { font-size: 13px; color: var(--text-2); }
.mono { font-family: var(--font-mono); }
.muted { color: var(--text-3); }

.page-banner {
  display: flex;
  gap: var(--sp-3);
  align-items: center;
  background: rgba(184, 111, 77, 0.12);
  border: 1px solid rgba(184, 111, 77, 0.35);
  border-radius: var(--r-md);
  padding: var(--sp-3) var(--sp-4);
  margin-bottom: var(--sp-4);
  font-size: 12px;
}
.banner-icon { color: var(--amber-bright); }
.banner-text { display: flex; gap: var(--sp-3); align-items: center; flex-wrap: wrap; }
.banner-retry {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--green-bright);
  border: 1px solid rgba(160, 183, 133, 0.35);
  border-radius: var(--r-sm);
  padding: 2px 8px;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sp-5);
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  padding: var(--sp-4) var(--sp-5);
  margin-bottom: var(--sp-5);
}
.tool-group { display: flex; align-items: center; gap: var(--sp-3); min-width: 0; max-width: 100%; }
.tool-label { font-size: 11px; color: var(--text-3); white-space: nowrap; }
.slider-wrap { position: relative; width: 200px; height: 20px; display: flex; align-items: center; }
.slider-track {
  position: absolute;
  left: 0; right: 0;
  height: 3px;
  background: var(--border-strong);
  border-radius: 2px;
}
.slider-fill {
  height: 100%;
  background: var(--green);
  border-radius: 2px;
}
.native-range {
  position: relative;
  width: 100%;
  -webkit-appearance: none;
  appearance: none;
  background: transparent;
  height: 20px;
}
.native-range::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 14px; height: 14px;
  border-radius: 50%;
  background: var(--green-bright);
  border: 2px solid var(--bg);
  cursor: pointer;
}
.native-range::-moz-range-thumb {
  width: 14px; height: 14px;
  border-radius: 50%;
  background: var(--green-bright);
  border: 2px solid var(--bg);
  cursor: pointer;
}
.year-out { font-size: 14px; color: var(--green-bright); min-width: 34px; }
.select {
  min-width: 0; max-width: 100%;
  background: var(--bg-elev);
  color: var(--text);
  border: 1px solid var(--border-strong);
  border-radius: var(--r-sm);
  padding: 4px 8px;
  font-family: inherit;
  font-size: 12px;
}
.scope { font-size: 10.5px; color: var(--text-3); margin-left: auto; }

.coverage {
  font-size: 11.5px;
  color: var(--text-2);
  border-left: 2px solid var(--border-strong);
  padding-left: var(--sp-3);
  margin: calc(var(--sp-5) * -1 + var(--sp-2)) 0 var(--sp-5);
}
.coverage.warn {
  color: var(--amber-bright);
  border-left-color: var(--amber);
}

.grid {
  display: grid;
  grid-template-columns: minmax(0, 1.72fr) minmax(320px, 1fr);
  gap: var(--sp-5);
  align-items: stretch;
  margin-bottom: var(--sp-5);
}
.map-panel {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  padding: var(--sp-4) var(--sp-4) var(--sp-3);
  display: flex;
  flex-direction: column;
}
.panel-head {
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  margin-bottom: var(--sp-2);
}
.panel-head .num { font-size: 10px; color: var(--text-3); letter-spacing: 1px; }
.panel-head h3 { font-family: var(--font-serif); font-size: 14px; font-weight: 600; }
.status { font-family: var(--font-mono); font-size: 11px; color: var(--text-3); margin-left: auto; }

.legend {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-4);
  padding-top: var(--sp-3);
  font-size: 11px;
  color: var(--text-2);
}
.legend-item { display: inline-flex; align-items: center; gap: var(--sp-2); }
.legend-item .mono { font-size: 10px; color: var(--text-3); }
.swatch { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }
.swatch.nodata { background: var(--bg-elev); border: 1px solid var(--border-strong); }

.top-list {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  padding: var(--sp-5);
  margin-bottom: var(--sp-5);
}
.top-list h3 {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  margin-bottom: var(--sp-4);
}
.top-list h3 .mono { font-family: var(--font-mono); font-size: 10.5px; color: var(--text-3); font-weight: 400; }
.top-list ol {
  padding: 0;
  list-style: none;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr));
  gap: var(--sp-2);
}
.county-btn {
  width: 100%;
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  text-align: left;
  padding: var(--sp-2) var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--r-sm);
  font-size: 12px;
  color: var(--text-2);
  transition: border-color var(--dur-fast), background var(--dur-fast);
}
.county-btn:hover { border-color: var(--border-strong); background: var(--bg-elev); }
.county-btn[aria-pressed='true'] {
  border-color: var(--green-bright);
  background: rgba(160, 183, 133, 0.12);
  color: var(--text);
}
.county-btn .cname { flex: 1; }
.county-btn .mono { font-family: var(--font-mono); font-size: 11px; color: var(--text-3); }
.county-btn .flag {
  font-size: 10px;
  color: var(--amber-bright);
  border: 1px solid rgba(230, 182, 85, 0.35);
  border-radius: var(--r-sm);
  padding: 0 4px;
}

@media (max-width: 1180px) {
  .grid { grid-template-columns: minmax(0, 1fr); }
  .scope { margin-left: 0; }
}
@media (max-width: 700px) {
  .page { padding: var(--sp-4) var(--sp-3) var(--sp-7); }
  .toolbar { gap: var(--sp-3); }
  .slider-wrap { width: 140px; }
}
</style>
