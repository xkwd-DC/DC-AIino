import http from './http'

export interface Observation {
  province_code: number
  province: string
  year: number
  yield_kg_ha: number
  grain_area_kha: number
  grain_production_10kt: number
  arithmetic_consistent: boolean
  source_url: string
  diagnosable: boolean
}

export function fetchObservations(signal: AbortSignal): Promise<{ rows: Observation[] }> {
  return http.get('/v12/observations', { signal })
}
