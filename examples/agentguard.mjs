// For synchronous command-line hosts. Pass only classifications derived by
// the trusted host. The request never controls options or the executable.
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const cli = fileURLToPath(new URL('../agentguard.py', import.meta.url))
const failure = Object.freeze({ decision: 'deny', reason: 'adapter_error', allowed: false })

export function check(request, { python = 'python3', native = true, readOnly = false } = {}) {
  try {
    if (typeof native !== 'boolean' || typeof readOnly !== 'boolean' ||
        !request || Object.getPrototypeOf(request) !== Object.prototype ||
        Object.keys(request).sort().join(',') !== 'action,count,label,target') return failure
    const { action, count, label, target } = request
    if (![action, label, target].every(s => typeof s === 'string' && s.length <= 16) ||
        !Number.isInteger(count) || count < 1 || count > 255) return failure
    const args = ['-I', cli, '--jsonl', '--require-write-mode']
    if (native) args.push('--native')
    if (readOnly) args.push('--read-only')
    const process = spawnSync(python, args, {
      input: JSON.stringify({ action, count, label, target }) + '\n',
      encoding: 'utf8', timeout: 5000, maxBuffer: 4096, shell: false
    })
    if (process.error || process.signal || process.stderr) return failure
    const { decision, reason } = JSON.parse(process.stdout)
    if (!['allow', 'deny', 'ask'].includes(decision) ||
        process.status !== { allow: 0, deny: 1, ask: 2 }[decision] ||
        typeof reason !== 'string' || !/^[a-z_]+$/.test(reason) ||
        (decision === 'allow') !== (reason === 'local')) return failure
    return Object.freeze({ decision, reason, allowed: decision === 'allow' })
  } catch {
    return failure
  }
}
