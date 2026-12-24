const intFmt = new Intl.NumberFormat('en-US')

/** HTML 转义，用于图表 tooltip 等拼接 HTML 的场景 */
export function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (ch) => {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]
  })
}

/** 千分位整数，空值返回 '—' */
export function fmtInt(value) {
  if (value === null || value === undefined || value === '') return '—'
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  return intFmt.format(Math.round(n))
}

/** 保留小数，空值返回 '—' */
export function fmtNum(value, digits = 2) {
  if (value === null || value === undefined || value === '') return '—'
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  return n.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}

/** 0-1 比率转百分比 */
export function fmtPct(value, digits = 2) {
  if (value === null || value === undefined || value === '') return '—'
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  return `${(n * 100).toFixed(digits)}%`
}

/** 以“万 / 亿”缩写大数，用于坐标轴与标签 */
export function fmtCompact(value) {
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  const abs = Math.abs(n)
  if (abs >= 1e8) return `${(n / 1e8).toFixed(1)}亿`
  if (abs >= 1e4) return `${(n / 1e4).toFixed(n >= 1e5 ? 0 : 1)}万`
  return intFmt.format(Math.round(n))
}

/** 小时数展示：>1000 取整，>100 保留 1 位，其余最多 2 位并去掉尾随 0 */
export function fmtHours(value) {
  if (value === null || value === undefined || value === '') return '—'
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  if (n >= 1000) return intFmt.format(Math.round(n))
  if (n >= 100) return n.toFixed(1)
  if (n === 0) return '0'
  return n.toFixed(2).replace(/\.?0+$/, '')
}

/** 美元价格 */
export function fmtPrice(value) {
  if (value === null || value === undefined || value === '') return '—'
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  return `$${n.toFixed(2)}`
}

/** 字节数展示 */
export function fmtBytes(bytes) {
  const n = Number(bytes)
  if (!Number.isFinite(n)) return '—'
  if (n >= 1024 * 1024) return `${(n / 1024 / 1024).toFixed(2)} MB`
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${n} B`
}

/** 金额格式化为美元整数/小数：用于大额 total */
export function fmtUsd(value) {
  if (value === null || value === undefined) return '—'
  return `$${Number(value).toFixed(2)}`
}
