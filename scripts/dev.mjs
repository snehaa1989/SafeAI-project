// Start both processes, or reuse an already running OpsPulse backend.
import { spawn } from 'node:child_process'

const children = []
let stopping = false
function stop(code = 0) {
  if (stopping) return
  stopping = true
  for (const child of children) child.kill()
  process.exitCode = code
}
function run(command, args) {
  const child = spawn(command, args, { stdio: 'inherit' })
  children.push(child)
  child.on('error', error => { console.error(error.message); stop(1) })
  child.on('exit', code => { if (!stopping) stop(code ?? 1) })
}
try {
  const response = await fetch('http://127.0.0.1:8000/api/health', { signal: AbortSignal.timeout(1500) })
  const health = await response.json()
  if (!response.ok || health.application !== 'OpsPulse') throw new Error('Port 8000 is occupied by another application.')
  console.log('Using the running OpsPulse backend on port 8000.')
} catch (error) {
  if (error.message.includes('occupied')) { console.error(error.message); process.exit(1) }
  run('uv', ['run', '--frozen', '--python', '3.12', 'python', '-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', '8000'])
  let ready = false
  for (let attempt = 0; attempt < 60 && !stopping; attempt++) {
    await new Promise(resolve => setTimeout(resolve, 500))
    try {
      const response = await fetch('http://127.0.0.1:8000/api/health', { signal: AbortSignal.timeout(1000) })
      if (response.ok && (await response.json()).application === 'OpsPulse') { ready = true; break }
    } catch { /* Backend is still starting. */ }
  }
  if (!ready) { console.error('OpsPulse backend did not become ready.'); stop(1) }
}
if (!stopping) run(process.execPath, ['node_modules/vite/bin/vite.js', '--host', '127.0.0.1'])
process.on('SIGINT', () => stop())
process.on('SIGTERM', () => stop())
