export const number = (value: number | null, decimals = 0) => value === null ? 'No data' : new Intl.NumberFormat('en-US', { maximumFractionDigits: decimals, minimumFractionDigits: decimals }).format(value)
export const percent = (value: number | null) => value === null ? 'No data' : `${number(value, 2)}%`
export const money = (value: number | null, decimals = 2) => value === null ? 'No data' : `$${number(value, decimals)}`
export const day = (value: string | null, year = false) => value ? new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', ...(year ? { year: 'numeric' as const } : {}), timeZone: 'UTC' }).format(new Date(`${value}T00:00:00Z`)) : 'No date'
export const period = (start: string | null, end: string | null) => start && end ? `${day(start)} – ${day(end, true)}` : 'No date coverage'
