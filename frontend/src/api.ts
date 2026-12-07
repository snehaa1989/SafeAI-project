export type DateRange = { start_date: string | null; end_date: string | null }
export type Filters = { service: string; start_date: string; end_date: string }
export type Metrics = {
  requests: number | null; errors: number | null; error_rate_pct: number | null
  max_daily_p95_ms: number | null
  max_daily_p95_at: { service: string; date: string; region: string } | null
  cost_usd: number | null; cost_per_1000_requests_usd: number | null; cost_requests: number | null
  record_count: number; latency_record_count: number; cost_record_count: number
}
export type Deterioration = {
  status: 'deteriorating' | 'no_deterioration_detected' | 'insufficient_data'
  reasons: string[]; current_start: string | null; current_end: string | null
  previous_start: string | null; previous_end: string | null
  error_rate: { previous_pct: number; current_pct: number; change_pp: number; flagged: boolean } | null
  latency: { previous_median_daily_p95_ms: number; current_median_daily_p95_ms: number; flagged: boolean } | null
  usage: { previous_requests: number; current_requests: number; change_requests: number; relative_change_pct: number; flagged: boolean } | null
  unavailable_reasons: Record<string, string>
}
export type Insight = {
  id: string; service: string; metric: string; metric_label: string
  type: 'deterioration' | 'usage_change'; attention_level: 'high' | 'medium' | 'info'
  previous_value: number; current_value: number; unit: string
  absolute_change: number; change_unit: string; relative_change_pct: number | null
  previous_period: DateRange; current_period: DateRange; message: string; action: string
}
export type ServicePerformance = Metrics & { service: string; deterioration: Deterioration }
export type Warning = { code: string; message: string; source_row: number; field: string | null; record: unknown }
export type Dashboard = {
  status: 'ok' | 'no_data'; data_range: DateRange; effective_date_range: DateRange
  available_services: string[]; filters: DateRange & { service: string | null }
  summary: Metrics & { expected_service_days: number; observed_service_days: number }
  daily: (Metrics & { date: string })[]; services: ServicePerformance[]
  insights: Insight[]; insight_default_limit: number
  quality: {
    counts: { source_records: number; usable_records: number; corrected_records: number; excluded_records: number; duplicate_records: number; conflicting_records: number; incomplete_records: number }
    counts_scope: string; issue_counts_by_code: Record<string, number>; warnings: Warning[]
    excluded_records: Warning[]; unscoped_warning_count: number
    missing_service_days: { service: string; date: string }[]
  }
}

export async function fetchDashboard(filters: Filters, signal: AbortSignal): Promise<Dashboard> {
  const query = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => { if (value) query.set(key, value) })
  const response = await fetch(`/api/dashboard?${query}`, { signal })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : `Unable to load operations data (HTTP ${response.status}).`)
  }
  return response.json() as Promise<Dashboard>
}
