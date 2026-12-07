import { useState } from 'react'
import type { Dashboard, Insight } from './api'
import { number, period } from './format'

function InsightCard({ insight, onSelect }: { insight: Insight; onSelect: (service: string) => void }) {
  const value = (n: number) => `${number(n, insight.unit === '%' ? 2 : 0)}${insight.unit === '%' ? '%' : ` ${insight.unit}`}`
  const signed = (n: number, digits: number) => `${n > 0 ? '+' : ''}${number(n, digits)}`
  return <article className={`attention-item insight-${insight.attention_level}`}>
    <div className="flex items-center justify-between gap-3"><button className="service-link" onClick={() => onSelect(insight.service)}>{insight.service}</button><span className={`status level-${insight.attention_level}`}>{insight.attention_level === 'high' ? 'High attention' : insight.attention_level === 'medium' ? 'Review traffic drop' : 'Capacity review'}</span></div>
    <p className="attention-label">{insight.type === 'deterioration' ? 'Performance degradation' : 'Usage change'}</p>
    <p className="evidence"><span>{insight.metric_label}</span><strong>{value(insight.previous_value)} → {value(insight.current_value)}</strong>
      <small>{signed(insight.absolute_change, insight.change_unit === 'percentage points' ? 2 : 0)} {insight.change_unit}{insight.relative_change_pct !== null ? ` (${signed(insight.relative_change_pct, 1)}%)` : ' · relative change unavailable from a zero baseline'}</small></p>
    <p className="comparison">Current: {period(insight.current_period.start_date, insight.current_period.end_date)}<br />Previous: {period(insight.previous_period.start_date, insight.previous_period.end_date)}</p>
    <p className="insight-explanation">{insight.message}</p>
    <p className="action"><strong>Next step</strong>{insight.action}</p>
  </article>
}

export function Attention({ data, onSelect }: { data: Dashboard; onSelect: (service: string) => void }) {
  const [expanded, setExpanded] = useState(false)
  const limit = Math.min(3, data.insight_default_limit)
  const insights = expanded ? data.insights : data.insights.slice(0, limit)
  const performanceAlerts = data.insights.some(i => i.type === 'deterioration')
  const limited = data.services.filter(s => Object.keys(s.deterioration.unavailable_reasons).length > 0)
  const evaluated = data.services.some(s => s.deterioration.error_rate !== null || s.deterioration.latency !== null)
  return <section className="card attention" aria-labelledby="attention-title">
    <div className="section-heading"><div><p className="eyebrow">Morning priorities</p><h2 id="attention-title">Needs your attention</h2></div><span className={performanceAlerts ? 'count-badge warning-count' : 'count-badge'}>{data.insights.length} insights</span></div>
    {!performanceAlerts && <div className="quiet-state"><strong>{evaluated ? 'No meaningful deterioration detected in available comparisons.' : 'Not enough data to assess performance deterioration.'}</strong><p>{data.insights.length ? 'Traffic changes below are review signals, not evidence of degradation.' : 'No performance alerts generated. Review coverage before drawing conclusions.'}</p></div>}
    {insights.map(insight => <InsightCard key={insight.id} insight={insight} onSelect={onSelect} />)}
    {data.insights.length > limit && <div className="insight-controls"><button className="secondary-button" onClick={() => setExpanded(e => !e)} aria-expanded={expanded}>{expanded ? 'Show top 3' : `Show all ${data.insights.length} insights`}</button></div>}
    {limited.length > 0 && <details className="limited-note"><summary>Comparison limits · {limited.length} {limited.length === 1 ? 'service' : 'services'}</summary>{limited.map(s => <div key={s.service}><strong>{s.service}</strong><ul>{Object.entries(s.deterioration.unavailable_reasons).map(([metric, reason]) => <li key={metric}>{metric.replaceAll('_', ' ')}: {reason}</li>)}</ul></div>)}</details>}
    <p className="section-footnote">Ranked by operational relevance. Thresholds are heuristic, not contractual service-level objectives.</p>
  </section>
}
