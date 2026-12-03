<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { exportSample, fetchCatalog, formatValue, predict, type Catalog, type Sample } from '@/api/provincialDiagnostics'
import ClimateScenario from '@/components/provincial/ClimateScenario.vue'
import ContributionProfile from '@/components/provincial/ContributionProfile.vue'
import SampleChecks from '@/components/provincial/SampleChecks.vue'
import ResearchEvidence from '@/components/provincial/ResearchEvidence.vue'
import '@/styles/provincial-diagnostics.css'

const route = useRoute()
const router = useRouter()
const catalog = ref<Catalog>()
const sample = ref<Sample>()
const catalogError = ref('')
const sampleError = ref('')
const busy = ref(false)
const retry = ref(0)
const pages = {
  '/shap': { title: '模型贡献', text: '查看各项历史单产与气候输入，分别将本次估计推高或拉低了多少。' },
  '/scenario': { title: '气候情景比较', text: '在同一省年上调整气候输入，比较同一模型的响应差值。' },
  '/pathway': { title: '诊断规则', text: '逐项检查所选省年的训练时间、输入范围、解释加和与基线误差。' },
  '/research': { title: '研究工作台', text: '核对省级单产模型的验证协议、同样本对照与复现材料。' },
} as const
const page = computed(() => pages[route.path as keyof typeof pages] ?? pages['/research'])
const isResearch = computed(() => page.value === pages['/research'])
const province = computed(() => {
  const provinces = catalog.value?.provinces ?? []
  return provinces.find(p => String(p.code) === route.query.province)?.code
    ?? provinces.find(p => p.code === 140000)?.code ?? provinces[0]?.code
})
const year = computed(() => {
  const years = catalog.value?.years ?? []
  const requested = typeof route.query.year === 'string' ? Number(route.query.year) : NaN
  if (!isResearch.value && years.length && Number.isInteger(requested) && requested >= 2011 && requested < Math.min(...years)) {
    return requested
  }
  return years.find(y => y === requested) ?? Math.max(...years)
})
const invalidQuery = computed(() => catalog.value && (
  (route.query.province != null && route.query.province !== String(province.value))
  || (route.query.year != null && route.query.year !== String(year.value))))
const fold = computed(() => catalog.value?.artifacts.find(item => item.year === year.value))
const observationOnly = computed(() => catalog.value && !fold.value)
const sampleQuery = computed(() => ({ province: province.value, year: Number.isFinite(year.value) ? year.value : undefined }))
const sampleKey = computed(() => `${province.value}-${year.value}`)

async function loadCatalog() {
  catalogError.value = ''
  try { catalog.value = await fetchCatalog() }
  catch (e) { catalogError.value = e instanceof Error ? e.message : '省年目录读取失败' }
}
onMounted(loadCatalog)

watch([province, year, retry], async ([code, testYear], _, onCleanup) => {
  sampleError.value = ''
  sample.value = undefined
  busy.value = false
  if (!code || !fold.value) return
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  busy.value = true
  try {
    const result = await predict(code, testYear, {}, controller.signal)
    if (!controller.signal.aborted) sample.value = result
  } catch (e) {
    if (!controller.signal.aborted) sampleError.value = e instanceof Error ? e.message : '样本读取失败'
  } finally {
    if (!controller.signal.aborted) busy.value = false
  }
})

function select(field: 'province' | 'year', event: Event) {
  const value = (event.target as HTMLSelectElement).value
  void router.replace({ path: route.path, query: {
    ...route.query, province: String(province.value), year: String(year.value), [field]: value,
  } })
}
</script>

<template>
  <article class="validated">
    <header class="page-heading">
      <div><h2>{{ page.title }}</h2><p>{{ page.text }}</p></div>
      <RouterLink v-if="isResearch" class="action" to="/data-lab">数据质检与导出 →</RouterLink>
    </header>
    <p v-if="catalogError" role="alert" class="notice">{{ catalogError }} <button class="action" @click="loadCatalog">重新读取目录</button></p>
    <p v-else-if="!catalog" role="status" class="hint">正在读取省年目录…</p>
    <template v-if="catalog">
      <div class="sample-controls">
        <label class="inline-control">省份<select :value="province" aria-label="省份" @change="select('province', $event)">
          <option v-for="p in catalog.provinces" :key="p.code" :value="p.code">{{ p.name }}</option>
        </select></label>
        <label class="inline-control">年份<select :value="year" aria-label="年份" @change="select('year', $event)">
          <option v-if="observationOnly" :value="year">{{ year }}（仅观测）</option>
          <option v-for="y in catalog.years" :key="y" :value="y">{{ y }}</option>
        </select></label>
        <span class="unit">省级 v12 · 年度单产</span>
        <button v-if="sample" class="action export" @click="exportSample(sample)">导出原样本 JSON</button>
      </div>
      <p v-if="invalidQuery" class="notice" role="status">链接中的省份或年份超出模型目录，当前展示上方所选的有效省年。</p>
      <p v-if="observationOnly" class="notice" role="status">
        {{ year }} 年可查公告单产。归因和情景覆盖 {{ Math.min(...catalog.years) }}–{{ Math.max(...catalog.years) }} 年，可在上方主动切换年份。
        <RouterLink :to="{ path: '/production-risk', query: sampleQuery }">返回该省年的风险地图 →</RouterLink>
      </p>
      <p v-if="sampleError" role="alert" class="notice">{{ sampleError }} <button class="action" @click="retry++">重新读取样本</button></p>
      <p v-if="busy" role="status" class="hint">正在读取原样本与模型贡献…</p>
      <section v-if="sample" class="reference" aria-label="所选真实省年样本">
        <div class="reference-title"><strong>{{ sample.province }} · {{ sample.year }}</strong>
          <a :href="sample.source_url" target="_blank" rel="noopener noreferrer">统计公告 ↗</a></div>
        <div class="measure"><small>公告单产 · kg/ha</small><b>{{ formatValue(sample.observed) }}</b></div>
        <div class="measure"><small>XGBoost 条件估计 · kg/ha</small><b>{{ formatValue(sample.prediction) }}</b></div>
        <div class="measure"><small>上一年单产基线 · kg/ha</small><b>{{ formatValue(sample.features.lag1!) }}</b></div>
      </section>
      <ResearchEvidence v-if="isResearch && fold" :catalog="catalog" :fold="fold" />
      <template v-else-if="sample && fold">
        <ContributionProfile v-if="route.path === '/shap'" :sample="sample" :features="catalog.features" />
        <ClimateScenario v-else-if="route.path === '/scenario'" :key="sampleKey" :sample="sample" :features="catalog.features" :fold="fold" />
        <SampleChecks v-else-if="route.path === '/pathway'" :sample="sample" :features="catalog.features" />
        <p v-if="route.path !== '/pathway' && sample.marginal_out_of_support.length" class="notice">
          该样本有输入超出训练范围，计算保留实测值。
          <RouterLink :to="{ path: '/pathway', query: { province, year } }">查看诊断规则 →</RouterLink>
        </p>
        <nav v-if="route.path === '/shap' || route.path === '/scenario'" class="actions" aria-label="同一省年分析">
          <RouterLink class="action" :to="{ path: '/production-risk', query: sampleQuery }">返回该省年的风险地图</RouterLink>
          <RouterLink v-if="route.path === '/shap'" class="action" :to="{ path: '/scenario', query: sampleQuery }">继续模拟该省年的气候情景 →</RouterLink>
          <RouterLink v-else class="action" :to="{ path: '/shap', query: sampleQuery }">查看原样本模型贡献 →</RouterLink>
        </nav>
      </template>
    </template>
  </article>
</template>
