import type { Dashboard, Deterioration, ServicePerformance } from './api'
import { day, money, number, percent, period } from './format'

export function PulseMark() {
  return <svg aria-hidden="true" viewBox="0 0 32 32" fill="none"><path d="M3 17h7l4-10 5 18 4-8h6" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
}

export function Status({ status }: { status: Deterioration['status'] }) {
  const labels = { deteriorating: 'Needs attention', insufficient_data: 'Limited data', no_deterioration_detected: 'No deterioration detected' }
  return <span className={`status ${status}`}>{labels[status]}</span>
}

export function KpiCards({ data }: { data: Dashboard }) {
  const s = data.summary
  const where = s.max_daily_p95_at
  const range = period(data.effective_date_range.start_date, data.effective_date_range.end_date)
  return <section aria-label="Key performance indicators" className="grid gap-4 md:grid-cols-3">
    <article className="card kpi"><div className="kpi-heading"><h2>Overall error rate</h2><span className="metric-symbol" aria-hidden="true">%</span></div>
      <p className="kpi-value">{percent(s.error_rate_pct)}</p><p className="kpi-description">{s.requests === null ? 'No request observations in this selection' : `${number(s.errors)} errors / ${number(s.requests)} requests`}</p>
      <div className="kpi-footer"><span>Request-weighted · selected period</span><small>{range}</small></div></article>
    <article className="card kpi"><div className="kpi-heading"><h2>Highest daily service P95</h2><span className="metric-symbol" aria-hidden="true">ms</span></div>
      <p className="kpi-value">{number(s.max_daily_p95_ms)}{s.max_daily_p95_ms !== null && <span> ms</span>}</p>
      <p className="kpi-description">{where ? `${where.service} · ${day(where.date)}` : 'No latency observations in this selection'}</p>
      <div className="kpi-footer"><span>Observed maximum, not a fleet P95</span><small>{s.latency_record_count} / {s.record_count} records have latency · {range}</small></div></article>
    <article className="card kpi"><div className="kpi-heading"><h2>Cost per 1,000 requests</h2><span className="metric-symbol" aria-hidden="true">$</span></div>
      <p className="kpi-value">{money(s.cost_per_1000_requests_usd, 3)}</p><p className="kpi-description">{s.cost_usd === null ? 'No valid cost observations in this selection' : `${money(s.cost_usd)} observed spend · USD`}</p>
      <div className="kpi-footer"><span>Cost and requests from matching records</span><small>{s.cost_record_count} / {s.record_count} records have cost · {range}</small></div></article>
  </section>
}

export { Attention } from './Attention'

const rank: Record<Deterioration['status'], number> = { deteriorating: 0, insufficient_data: 1, no_deterioration_detected: 2 }
function Change({ service }: { service: ServicePerformance }) {
  const signal = service.deterioration
  return <span title={`${period(signal.current_start, signal.current_end)} vs. ${period(signal.previous_start, signal.previous_end)}`}>
    {signal.error_rate ? `${signal.error_rate.change_pp > 0 ? '+' : ''}${number(signal.error_rate.change_pp, 2)} pp error rate` : 'Error comparison unavailable'}
    {signal.latency && <small>{number(signal.latency.previous_median_daily_p95_ms)} → {number(signal.latency.current_median_daily_p95_ms)} ms median daily P95</small>}
    {signal.usage && <small>{signal.usage.relative_change_pct > 0 ? '+' : ''}{number(signal.usage.relative_change_pct, 1)}% requests{signal.usage.flagged ? ' · large usage change' : ''}</small>}
    {signal.status === 'insufficient_data' && <small>Some comparisons unavailable</small>}
  </span>
}

export function PerformanceTable({ data, onSelect }: { data: Dashboard; onSelect: (service: string) => void }) {
  const insightRank = (name: string) => { const position = data.insights.findIndex(i => i.service === name); return position < 0 ? Number.MAX_SAFE_INTEGER : position }
  const services = [...data.services].sort((a, b) => insightRank(a.service) - insightRank(b.service) || rank[a.deterioration.status] - rank[b.deterioration.status] || (b.errors ?? -1) - (a.errors ?? -1))
  const comparison = services[0]?.deterioration
  return <section className="card" aria-labelledby="performance-title">
    <div className="section-heading"><div><h2 id="performance-title">Service performance</h2><p>Prioritized by ranked insights, then comparison status and error count.</p></div><span className="count-badge">{services.length} {services.length === 1 ? 'service' : 'services'}</span></div>
    <div className="table-scroll" role="region" aria-label="Service performance, scroll horizontally for all columns" tabIndex={0}>
      <table><thead><tr><th scope="col">Service</th><th scope="col">Requests</th><th scope="col">Error rate</th><th scope="col">Max daily P95</th><th scope="col">Cost / 1k</th><th scope="col">7-day comparison</th><th scope="col">Attention status</th></tr></thead>
        <tbody>{services.map(s => <tr key={s.service} className={s.deterioration.status === 'deteriorating' ? 'attention-row' : ''}>
          <th scope="row"><button className="service-link" onClick={() => onSelect(s.service)}>{s.service}</button><small>{s.record_count} observed records</small></th>
          <td>{number(s.requests)}</td><td>{percent(s.error_rate_pct)}<small>{number(s.errors)} errors</small></td>
          <td>{number(s.max_daily_p95_ms)}{s.max_daily_p95_ms !== null ? ' ms' : ''}</td><td>{money(s.cost_per_1000_requests_usd, 3)}</td>
          <td><Change service={s} /></td><td><Status status={s.deterioration.status} /></td>
        </tr>)}</tbody></table>
    </div>
    <p className="table-note">{comparison && comparison.current_start ? `${period(comparison.current_start, comparison.current_end)} vs. ${period(comparison.previous_start, comparison.previous_end)}. ` : ''}Unavailable comparisons are labeled. pp = percentage points. Totals may be partial.</p>
  </section>
}

export function QualityNotice({ data }: { data: Dashboard }) {
  const q = data.quality
  const affected = q.warnings.length > 0 || q.missing_service_days.length > 0
  return <section className={`quality-notice ${affected ? 'has-issues' : ''}`} aria-labelledby="quality-title">
    <div><h2 id="quality-title">Data quality & coverage</h2><p>{data.summary.observed_service_days} / {data.summary.expected_service_days} service-days represented in this selection. Missing values remain unavailable; partial totals are not estimates.</p></div>
    <details><summary>{affected ? 'Review data quality notes' : 'View source data handling'}</summary>
      <p>Entire source dataset: {q.counts.source_records} records; {q.counts.usable_records} usable. {q.counts.duplicate_records} duplicate and {q.counts.conflicting_records} conflicting records excluded. {q.counts.corrected_records} records corrected; {q.counts.incomplete_records} incomplete. Categories overlap. Original records are preserved.</p>
      {q.warnings.length > 0 && <ul>{q.warnings.map(w => <li key={`${w.source_row}-${w.code}-${w.field}`}><strong>Source row {w.source_row}{w.field ? ` · ${w.field}` : ''}:</strong> {w.message}<details><summary>Original record</summary><pre>{JSON.stringify(w.record, null, 2)}</pre></details></li>)}</ul>}
      {q.missing_service_days.length > 0 && <p>Missing usable service-days: {q.missing_service_days.map(g => `${g.service} (${day(g.date)})`).join(', ')}.</p>}
      {!affected && <p>No quality warnings in this selection.</p>}
    </details>
  </section>
}
