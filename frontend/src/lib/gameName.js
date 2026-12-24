/**
 * 游戏名称展示优先级与证据说明。
 * 官方 game_name 来自 Version 1 的 item_name；缺失时可使用同一数据集评论语料
 * 共识推断出的 inferred_name（标注"语料推断"），始终不覆盖官方字段。
 */
import { fmtInt, fmtPct } from './format'

export function nameStatus(row) {
  if (!row) return 'missing'
  if (row.name_status) return row.name_status
  if (row.game_name) return 'official'
  if (row.inferred_name) return 'inferred'
  return 'missing'
}

export function displayName(row) {
  if (!row) return 'App ID —'
  return row.display_name || row.game_name || row.inferred_name || `App ID ${row.item_id}`
}

export function storeUrl(row) {
  if (!row) return '#'
  return row.store_url || `https://store.steampowered.com/app/${row.item_id}/`
}

/** 名称证据提示（用于 title / tooltip） */
export function nameHint(row) {
  if (!row) return ''
  const status = nameStatus(row)
  if (status === 'official') {
    return `官方名称（来自 UCSD Steam Version 1 的 item_name）· App ID ${row.item_id}`
  }
  if (status === 'inferred') {
    const e = row.name_evidence
    const evidence = e
      ? `该游戏 ${fmtInt(e.inferred_name_review_count)} 条评论中有 ${fmtInt(e.inferred_name_mentions)} 条提及“${e.inferred_name_phrase}”（全语料 ${fmtInt(e.inferred_name_corpus_mentions)} 条，专属性 ${fmtPct(e.inferred_name_purity)}）`
      : '来自本数据集评论语料的共识提及'
    return `语料推断名称（非 Version 1 官方字段）：${evidence}；点击 ↗ 可在 Steam 商店核实 App ID ${row.item_id}`
  }
  return `Version 1 未提供该游戏名称，且评论语料证据不足，按 App ID 展示；点击 ↗ 可在 Steam 商店核实 App ID ${row.item_id}`
}

/** 用于 ECharts tooltip 的状态后缀 */
export function nameStatusSuffix(row) {
  return nameStatus(row) === 'inferred' ? ' · 语料推断' : ''
}
