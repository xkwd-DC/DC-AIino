<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { fetchEvaluation, formatValue, type Catalog, type Fold, type Metric } from '@/api/provincialDiagnostics'

defineProps<{ catalog: Catalog; fold: Fold }>()
const metrics = ref<Metric[]>([])
const scope = ref('post2018')
const error = ref('')
const loading = ref(true)
const labels: Record<string, string> = {
  last_year: '上一年单产', mean3: '过去三年均值', province_mean: '训练期省均值', province_trend: '历史线性趋势',
  ridge_history_climate: 'Ridge · 历史与气候', rf_history_climate: '随机森林 · 历史与气候',
  xgb_history: 'XGBoost · 历史', xgb_history_climate: 'XGBoost · 历史与气候',
  xgb_plus_ndvi_exploratory: 'XGBoost ＋ NDVI（探索）', xgb_plus_lst_exploratory: 'XGBoost ＋ NDVI/LST（探索）',
  global_mean: '训练集全局均值', ridge_climate: 'Ridge · 气候', xgb_climate: 'XGBoost · 气候',
  xgb_ndvi_exploratory: 'XGBoost ＋ NDVI（探索）', xgb_lst_exploratory: 'XGBoost ＋ NDVI/LST（探索）',
}
const rows = computed(() => metrics.value.filter(m => m.scope === scope.value))
const reference = computed(() => rows.value.find(m => m.model === (scope.value === 'leave_province_out' ? 'global_mean' : 'last_year')))
const model = computed(() => rows.value.find(m => m.model === (scope.value === 'leave_province_out' ? 'xgb_climate' : 'xgb_history_climate')))

async function load() {
  loading.value = true
  error.value = ''
  try { metrics.value = (await fetchEvaluation()).pooled }
  catch (e) { error.value = e instanceof Error ? e.message : '验证结果读取失败' }
  finally { loading.value = false }
}
onMounted(load)
</script>

<template>
  <section class="sheet">
    <header class="section-title">
      <div><h3>同样本对照实验</h3><p>按外折测试样本合并计算，MAE 与 RMSE 越小越好。</p></div>
      <label class="inline-control">验证协议<select v-model="scope">
        <option value="post2018">主验证 · 2021—2023 年向前</option>
        <option value="full_period">敏感性 · 2019—2023 年向前</option>
        <option value="leave_province_out">空间验证 · 留一省</option>
      </select></label>
    </header>
    <p v-if="loading" class="hint" role="status">正在读取验证结果…</p>
    <p v-else-if="error" role="alert" class="notice">{{ error }} <button class="action" @click="load">重试</button></p>
    <template v-else>
      <p v-if="reference && model" class="equation">{{ labels[reference.model] }}的 RMSE 为 {{ formatValue(reference.rmse, 3) }} kg/ha，{{ labels[model.model] }}为 {{ formatValue(model.rmse, 3) }} kg/ha。</p>
      <div class="table-scroll" tabindex="0" role="region" aria-label="验证指标表，可横向滚动"><table>
        <caption class="sr-only">各方法的合并外折指标</caption>
        <thead><tr><th scope="col">方法</th><th scope="col">样本数</th><th scope="col">MAE · kg/ha</th><th scope="col">RMSE · kg/ha</th><th scope="col">R²</th></tr></thead>
        <tbody><tr v-for="m in rows" :key="m.model"><th scope="row">{{ labels[m.model] ?? m.model }}</th>
          <td>{{ m.n }}</td><td>{{ formatValue(m.mae, 3) }}</td><td>{{ formatValue(m.rmse, 3) }}</td><td>{{ m.r2?.toFixed(4) ?? '不适用' }}</td></tr></tbody>
      </table></div>
      <p class="hint">{{ scope === 'leave_province_out' ? '整省留出，训练和输入均不使用留出省历史单产。' : scope === 'full_period' ? '完整时期跨越农业普查统计修订边界，作为敏感性分析。' : '主验证的训练样本和历史特征均从 2018 年起取值，依次留出三个完整年份。' }} NDVI / LST 仅用于质量来源待核的探索性比较。</p>
    </template>
  </section>
  <section class="sheet">
    <header class="section-title"><h3>省级模型卡</h3><span class="unit">{{ catalog.version }}</span></header>
    <dl class="model-facts">
      <div><dt>目标与时点</dt><dd>年度粮食单产（kg/ha），在全年的气候观测齐备后进行回顾估计。</dd></div>
      <div><dt>模型输入</dt><dd>{{ catalog.features.map(f => f.label).join('、') }}。气候取自 NASA POWER 省级代表点。</dd></div>
      <div><dt>所选模型</dt><dd>{{ fold.year }} 年外折，训练截至 {{ fold.train_max_year }} 年，共 {{ fold.train_n }} 个省年。</dd></div>
      <div><dt>固定训练参数</dt><dd>{{ catalog.protocol.xgb_params.n_estimators }} 棵树，最大深度 {{ catalog.protocol.xgb_params.max_depth }}，学习率 {{ catalog.protocol.xgb_params.learning_rate }}，随机种子 {{ catalog.protocol.frozen_seed }}。</dd></div>
      <div><dt>模型 SHA-256</dt><dd><code>{{ fold.sha256 }}</code></dd></div>
      <div><dt>数据口径</dt><dd>单产取自年度首次发布公告。{{ catalog.protocol.excluded_rows.length }} 条面积、产量和单产关系存在冲突的记录已从训练与历史特征中排除。</dd></div>
    </dl>
    <div class="actions"><a class="primary" href="/api/v12/repro-bundle" download>下载复现包 · ZIP</a><RouterLink class="action" to="/data-lab">进入数据质检与导出 →</RouterLink></div>
    <p class="hint">复现包包含统计公告原页、年度输入、训练脚本、外折模型、实验结果和逐文件校验值。</p>
  </section>
</template>
