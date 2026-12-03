<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { Observation } from '@/api/provincialObservations'

const props = defineProps<{
  rows: Observation[]
  selected: number
  range: [number, number]
  changes?: ReadonlyMap<number, number>
}>()
const emit = defineEmits<{ select: [code: number] }>()
const surface = ref<HTMLDivElement | null>(null)
const status = ref<'loading' | 'ready' | 'error'>('loading')
const controller = new AbortController()
const mapName = 'v12-provinces'
const colors = ['#efe7c3', '#c8d2a4', '#8ab593', '#4d8e77', '#1b6555']
const declineBands = [
  { value: 0, label: '持平或上升', color: '#d6e4c8' },
  { gt: 0, lt: 2, label: '下降不足 2%', color: '#f8d891' },
  { gte: 2, lt: 5, label: '下降 2%–不足 5%', color: '#e99a57' },
  { gte: 5, label: '下降 5% 或以上', color: '#ad492f' },
]
let chart: echarts.ECharts | undefined
let resize: ResizeObserver | undefined

// The local boundary file uses the short forms (e.g. 广西), the panel the official names.
function boundaryName(name: string) {
  return name.replace(/(?:壮族自治区|回族自治区|维吾尔自治区|自治区|省|市)$/, '')
}

function render() {
  if (!chart) return
  const rows = props.rows
  const changes = props.changes
  chart.setOption({
    animation: false,
    tooltip: {
      trigger: 'item', renderMode: 'richText', confine: true,
      formatter: (p: { name: string }) => {
        const row = rows.find(r => r.province === p.name)
        if (!row) return p.name + ' · 无公告记录'
        if (changes) {
          const change = changes.get(row.province_code)
          if (change === undefined) return row.province + ' · 无可比较数据'
          return row.province + '\n较上年 ' + (change / 100).toLocaleString('zh-CN', {
            style: 'percent', maximumFractionDigits: 2, signDisplay: 'exceptZero',
          })
        }
        const note = row.arithmetic_consistent ? '' : '\n公告算术校验存疑'
        return row.province + '\n' + row.yield_kg_ha.toLocaleString('zh-CN') + ' kg/ha' + note
      },
    },
    visualMap: changes ? {
      show: false, type: 'piecewise', pieces: declineBands, outOfRange: { color: '#d9dfd8' },
    } : {
      show: false, min: props.range[0], max: props.range[1],
      inRange: { color: colors }, outOfRange: { color: '#d9dfd8' },
    },
    series: [{
      type: 'map', map: mapName, selectedMode: false,
      left: 'center', top: 'center', zoom: 1.15,
      nameMap: Object.fromEntries(rows.map(r => [boundaryName(r.province), r.province])),
      itemStyle: { borderColor: '#fcfcf7', borderWidth: 1, areaColor: '#d9dfd8' },
      emphasis: { itemStyle: { borderColor: '#234a3e', borderWidth: 2 }, label: { show: false } },
      data: rows.map(r => ({
        name: r.province, value: changes
          ? (changes.has(r.province_code) ? Math.max(0, -changes.get(r.province_code)!) : '-')
          : r.yield_kg_ha,
        itemStyle: r.province_code === props.selected ? { borderColor: '#192f29', borderWidth: 2.8 } : {},
        label: { show: r.province_code === props.selected, formatter: boundaryName(r.province),
          color: '#172b23', backgroundColor: '#fafcf3', padding: [3, 5], borderRadius: 2 },
      })),
    }],
  }, true)
}

async function init() {
  status.value = 'loading'
  try {
    if (!echarts.getMap(mapName)) {
      const response = await fetch('/maps/china.json', { signal: controller.signal })
      if (!response.ok) throw new Error('地图加载失败')
      const boundary = await response.json()
      if (controller.signal.aborted) return
      echarts.registerMap(mapName, boundary)
    }
    if (!surface.value || controller.signal.aborted) return
    chart = echarts.init(surface.value)
    render()
    chart.on('click', p => {
      const row = props.rows.find(r => r.province === p.name)
      if (row) emit('select', row.province_code)
    })
    resize = new ResizeObserver(() => chart?.resize())
    resize.observe(surface.value)
    status.value = 'ready'
  } catch {
    chart?.dispose()
    chart = undefined
    if (!controller.signal.aborted) status.value = 'error'
  }
}
watch(() => [props.rows, props.selected, props.range, props.changes], render)
onMounted(init)
onBeforeUnmount(() => { controller.abort(); resize?.disconnect(); chart?.dispose() })
</script>

<template>
  <div class="frame">
    <div ref="surface" class="map" role="img"
      :aria-label="changes ? '省级粮食单产下滑分布图。可用省份选择框查看各省读数。' : '省级粮食单产分布图。可用省份选择框查看各省读数。'" />
    <div v-if="status === 'loading'" class="map-state" role="status">正在加载省界…</div>
    <div v-if="status === 'error'" class="map-state" role="alert">
      省界加载失败，可继续用省份选择框查询。<button @click="init">重试</button>
    </div>
  </div>
  <div v-if="changes" class="legend">
    <span v-for="band in declineBands" :key="band.label" class="band">
      <i :style="{ background: band.color }" aria-hidden="true"></i>{{ band.label }}
    </span>
    <span class="no-data">无可比数据</span>
  </div>
  <div v-else class="legend">
    <span>{{ range[0].toLocaleString('zh-CN') }}</span>
    <span class="scale" :style="{ background: 'linear-gradient(to right,' + colors.join(',') + ')' }"></span>
    <span>{{ range[1].toLocaleString('zh-CN') }} kg/ha</span>
    <span class="no-data">无记录</span>
  </div>
</template>

<style scoped>
.frame { position: relative; overflow: hidden; }
.map { height: clamp(260px, 34vw, 440px); width: 100%; }
.map-state { position: absolute; inset: 0; display: grid; place-content: center; text-align: center; color: #355245; }
.map-state button { margin: 8px auto; text-decoration: underline; }
.legend { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 8px; font-size: 12px; color: #42574b; }
.scale { height: 9px; width: min(96px, 18vw); border-radius: 2px; }
.no-data { margin-left: 8px; display: inline-flex; align-items: center; gap: 4px; }
.no-data::before { content: ''; display: block; width: 12px; height: 9px; background: #d9dfd8; }
.band { display: inline-flex; align-items: center; gap: 4px; }
.band i { width: 12px; height: 9px; }
</style>
