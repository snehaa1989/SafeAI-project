import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Dashboard } from './api'
import { day, number, period } from './format'

export default function TrendChart({ data }: { data: Dashboard }) {
  return <section className="card chart-card" aria-labelledby="usage-title">
    <div className="section-heading"><div><h2 id="usage-title">Usage trends</h2><p>Daily requests · {data.filters.service ?? 'All services'}</p></div><span className="chart-key"><i /> Requests</span></div>
    <div className="chart-summary"><strong>{number(data.summary.requests)}</strong><span>observed requests<br />{period(data.effective_date_range.start_date, data.effective_date_range.end_date)}</span></div>
    <div className="chart-frame" role="img" aria-label="Daily request counts for the selected services and dates. Exact values are available in the expandable table below.">
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <LineChart data={data.daily} margin={{ top: 16, right: 20, left: 8, bottom: 24 }} accessibilityLayer>
          <CartesianGrid stroke="#e7ecf2" vertical={false} strokeDasharray="3 3" />
          <XAxis dataKey="date" tickFormatter={value => day(String(value))} minTickGap={30} tick={{ fontSize: 12, fill: '#58667a' }} tickLine={false} axisLine={false} dy={8} label={{ value: 'Date', position: 'bottom', offset: 12, fill: '#58667a', fontSize: 12 }} />
          <YAxis width={62} tickFormatter={value => new Intl.NumberFormat('en-US', { notation: 'compact' }).format(Number(value))} tick={{ fontSize: 12, fill: '#58667a' }} tickLine={false} axisLine={false} label={{ value: 'Requests', angle: -90, position: 'insideLeft', fill: '#58667a', fontSize: 12 }} />
          <Tooltip content={({ active, payload, label }) => active && payload?.length ? <div className="chart-tooltip"><strong>{day(String(label), true)}</strong><p>{number(payload[0].payload.requests)} requests</p><small>{payload[0].payload.record_count} / {data.services.length} service observations</small></div> : null} />
          <Line type="linear" dataKey="requests" stroke="#2563eb" strokeWidth={2.5} dot={data.daily.length < 3 ? { r: 4 } : false} activeDot={{ r: 5 }} connectNulls={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
    <div className="chart-bottom"><p>Available observations only. Partial days may understate usage; missing days remain gaps.</p><details><summary>View daily values</summary><div className="daily-values">{data.daily.map(d => <p key={d.date}><span>{day(d.date)}</span><strong>{number(d.requests)}</strong><span>{d.record_count} / {data.services.length} services</span></p>)}</div></details></div>
  </section>
}
