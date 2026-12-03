<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { exportSample, formatValue, predict, signed, type Feature, type Fold, type Sample } from '@/api/provincialDiagnostics'
import ContributionProfile from './ContributionProfile.vue'

const props = defineProps<{ sample: Sample; features: Feature[]; fold: Fold }>()
const climate = computed(() => props.features.filter(f => f.editable).map(field => ({
  ...field, bounds: props.fold.bounds[field.key]!, observed: props.sample.features[field.key]!,
})))
const edits = ref<Record<string, string | number>>({})
const overrides = computed(() => Object.fromEntries(Object.entries(edits.value)
  .filter(([, value]) => String(value).trim() !== '').map(([key, value]) => [key, Number(value)])))
const result = ref<Sample>()
const error = ref('')
const busy = ref(false)
const controller = new AbortController()
onBeforeUnmount(() => controller.abort())

function clearResult() {
  result.value = undefined
  error.value = ''
}

function sliderValue(field: (typeof climate.value)[number]) {
  const [low, high] = field.bounds
  return Math.min(high, Math.max(low, overrides.value[field.key] ?? field.observed))
}

function moveSlider(field: (typeof climate.value)[number], event: Event) {
  const [low, high] = field.bounds
  const value = (event.target as HTMLInputElement).valueAsNumber
  edits.value[field.key] = Math.min(high, Math.max(low, Number(value.toFixed(4))))
  clearResult()
}

async function compare() {
  clearResult()
  busy.value = true
  try {
    result.value = await predict(props.sample.province_code, props.sample.year, overrides.value, controller.signal)
  } catch (e) {
    if (!controller.signal.aborted) error.value = e instanceof Error ? e.message : '情景计算失败'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="sheet">
    <header class="section-title"><div><h3>调整年度气候输入</h3><p>可拖动滑块或直接输入。空白字段沿用该省年观测，历史单产输入固定。</p></div></header>
    <form @submit.prevent="compare">
      <div class="climate-fields">
        <div v-for="field in climate" :key="field.key" class="climate-field">
          <label :for="'input-' + field.key">{{ field.label }}（{{ field.unit }}）</label>
          <input :id="'input-' + field.key" v-model="edits[field.key]" type="number" step="any" :disabled="busy"
            :min="field.bounds[0]" :max="field.bounds[1]"
            :aria-describedby="'range-' + field.key" :placeholder="'原值 ' + formatValue(field.observed, 4)" @input="clearResult">
          <input type="range" step="any" :disabled="busy" :min="field.bounds[0]" :max="field.bounds[1]"
            :value="sliderValue(field)" :aria-label="field.label + '滑块'"
            :aria-describedby="'range-' + field.key" @input="moveSlider(field, $event)">
          <small :id="'range-' + field.key">
            实测 {{ formatValue(field.observed, 4) }} · 训练范围 {{ field.bounds.map(v => formatValue(v, 4)).join(' 至 ') }}
          </small>
        </div>
      </div>
      <div class="actions"><button type="submit" class="primary" :disabled="busy || !Object.keys(overrides).length">{{ busy ? '计算中…' : '比较情景' }}</button>
        <button type="button" class="action" :disabled="busy || !Object.keys(edits).length" @click="edits = {}; clearResult()">重置输入</button></div>
    </form>
    <p v-if="error" class="notice" role="alert">{{ error }}</p>
    <div v-if="result" class="comparison" aria-live="polite">
      <div><small>原样本估计</small><strong>{{ formatValue(result.original_prediction) }}</strong></div>
      <div><small>情景估计</small><strong>{{ formatValue(result.prediction) }}</strong></div>
      <div><small>响应差值 · kg/ha</small><strong>{{ signed(result.scenario_delta) }}</strong></div>
    </div>
    <div v-if="result" class="actions"><button class="action" @click="exportSample(result)">导出情景 JSON</button></div>
    <p class="hint">响应差值表示固定历史单产后模型对气候输入的条件响应。训练范围只检查单项边界，多个输入的组合合理性仍需复核。</p>
  </section>
  <ContributionProfile v-if="result" :sample="result" :features="features" />
</template>
