import { lazy, Suspense, useEffect, useState } from 'react'
import { fetchDashboard, type Dashboard, type Filters } from './api'
import { Attention, KpiCards, PerformanceTable, PulseMark, QualityNotice } from './components'
import { period } from './format'
const TrendChart = lazy(() => import('./TrendChart'))

const initialFilters: Filters = { service: '', start_date: '', end_date: '' }

export default function App() {
  const [filters, setFilters] = useState<Filters>(initialFilters)
  const [data, setData] = useState<Dashboard | null>(null)
  const [catalog, setCatalog] = useState<Pick<Dashboard, 'available_services' | 'data_range'> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError(''); setLoading(true)
    if (filters.start_date && filters.end_date && filters.start_date > filters.end_date) {
      setError('Start date must be on or before end date.'); setLoading(false)
      return () => controller.abort()
    }
    fetchDashboard(filters, controller.signal).then(result => {
      if (controller.signal.aborted) return
      setData(result); setCatalog(result)
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Unable to connect to OpsPulse.')
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [filters, attempt])

  const selectService = (service: string) => setFilters(current => ({ ...current, service }))
  const reset = () => setFilters({ ...initialFilters })
  return <>
    <a className="skip-link" href="#overview">Skip to dashboard</a>
    <header className="app-header"><div className="header-inner"><a href="/" className="brand" aria-label="OpsPulse home"><span className="brand-mark"><PulseMark /></span><span>OpsPulse<small>Service Usage & Operations Intelligence</small></span></a><div className="dataset-label"><span className="eyebrow">Dataset coverage</span><strong>{catalog ? period(catalog.data_range.start_date, catalog.data_range.end_date) : 'Loading coverage…'}</strong><span>Historical snapshot</span></div></div></header>
    <main id="overview" className="page-shell">
      <div className="page-title"><div><p className="eyebrow">Your daily briefing</p><h1>Operations overview</h1><p>Spot changes. Prioritize investigation. Keep services moving.</p></div><span className="snapshot-label">Service operations</span></div>
      <section className="card filters" aria-label="Dashboard filters">
        <label className="service-filter">Service<select value={filters.service} onChange={e => selectService(e.target.value)} disabled={!catalog}><option value="">All Services</option>{catalog?.available_services.map(s => <option key={s} value={s}>{s}</option>)}</select></label>
        <label>Start date<input type="date" aria-label="Start date" min={catalog?.data_range.start_date ?? undefined} max={catalog?.data_range.end_date ?? undefined} value={filters.start_date || catalog?.data_range.start_date || ''} onInput={e => { const value = e.currentTarget.value; setFilters(f => ({ ...f, start_date: value })) }} disabled={!catalog?.data_range.start_date} /></label>
        <label>End date<input type="date" aria-label="End date" min={catalog?.data_range.start_date ?? undefined} max={catalog?.data_range.end_date ?? undefined} value={filters.end_date || catalog?.data_range.end_date || ''} onInput={e => { const value = e.currentTarget.value; setFilters(f => ({ ...f, end_date: value })) }} disabled={!catalog?.data_range.end_date} /></label>
        <button className="secondary-button reset-button" onClick={reset}>Reset filters</button>
      </section>
      <div aria-live="polite" className="selection-label">{loading ? 'Loading selected service data…' : data ? `${data.filters.service ?? 'All services'} · ${period(data.effective_date_range.start_date, data.effective_date_range.end_date)}` : 'Adjust the filters or retry to load data.'}</div>
      {loading && <div className="loading-state" role="status"><div className="grid gap-4 md:grid-cols-3">{[1, 2, 3].map(n => <div className="card skeleton-card" key={n}><div /><div /><div /></div>)}</div><div className="card loading-message">Loading your operations briefing…</div></div>}
      {error && <section className="card error-state" role="alert"><h2>We couldn’t load this view</h2><p>{error}</p><p>Check your date selection and that the backend is running.</p><button className="primary-button" onClick={() => setAttempt(a => a + 1)}>Retry</button></section>}
      {data && <>
        {data.status === 'no_data' && <section className="card empty-state"><h2>{data.available_services.length ? 'No usable observations for this selection' : 'No service data available'}</h2><p>{data.available_services.length ? 'Try another service or date range. Missing or conflicting observations are explained below.' : 'The source dataset is empty or has no usable service identities. Add valid source data and restart the backend.'}</p><button className="secondary-button" onClick={reset}>Reset filters</button></section>}
        <KpiCards data={data} />
        {data.status === 'ok' && <div className="overview-grid"><Suspense fallback={<div className="card loading-message" role="status">Loading usage chart…</div>}><TrendChart data={data} /></Suspense><Attention key={JSON.stringify(data.filters)} data={data} onSelect={selectService} /></div>}
        {data.services.length > 0 && <PerformanceTable data={data} onSelect={selectService} />}
        <QualityNotice data={data} />
      </>}
      <footer className="page-footer"><span>OpsPulse <span aria-hidden="true">/</span> Operations intelligence</span><span>Historical observations · No live monitoring</span></footer>
    </main>
  </>
}
