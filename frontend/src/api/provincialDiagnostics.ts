import http from './http'

export interface Feature {
  key: string
  label: string
  unit: string
  editable: boolean
}

export interface Fold {
  year: number
  train_n: number
  train_max_year: number
  sha256: string
  bounds: Record<string, [number, number]>
}

export interface Catalog {
  version: string
  years: number[]
  provinces: { code: number; name: string }[]
  features: Feature[]
  artifacts: Fold[]
  protocol: {
    frozen_seed: number
    xgb_params: { n_estimators: number; max_depth: number; learning_rate: number }
    excluded_rows: { province_code: number; year: number }[]
  }
}

export interface Sample {
  province_code: number
  province: string
  year: number
  prediction: number
  observed: number
  original_prediction: number
  scenario_delta: number
  base_value: number
  contributions: Record<string, number>
  features: Record<string, number>
  overrides: Record<string, number>
  train_max_year: number
  train_n: number
  model_sha256: string
  additivity_error: number
  marginal_out_of_support: string[]
  source_url: string
}

export interface Metric {
  scope: string
  model: string
  n: number
  mae: number
  rmse: number
  r2: number | null
}

export function fetchCatalog(): Promise<Catalog> {
  return http.get('/v12/catalog')
}

export function fetchEvaluation(): Promise<{ pooled: Metric[] }> {
  return http.get('/v12/evaluation')
}

export function predict(province: number, year: number, overrides: Record<string, number>, signal: AbortSignal): Promise<Sample> {
  return http.post('/v12/predict', { province_code: province, year, overrides }, { signal })
}

export function formatValue(value: number, digits = 1) {
  return value.toLocaleString('zh-CN', { maximumFractionDigits: digits })
}

export function signed(value: number) {
  return (value > 0 ? '+' : '') + formatValue(value)
}

export function exportSample(sample: Sample) {
  const blob = new Blob([JSON.stringify(sample, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  const scenario = Object.keys(sample.overrides).length > 0 ? '-scenario' : ''
  link.download = `provincial-v12-${sample.province_code}-${sample.year}${scenario}.json`
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
