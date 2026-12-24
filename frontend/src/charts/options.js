/**
 * ECharts 配置构造器集合。
 * 统一深色主题、tooltip 与坐标轴样式，各页面只负责传入真实数据。
 */
import { esc, fmtCompact, fmtHours, fmtInt, fmtNum, fmtPct } from '../lib/format'
import { displayName, nameStatusSuffix } from '../lib/gameName'

export const C = {
  blue: '#4db5ff',
  cyan: '#22d3ee',
  green: '#34d399',
  amber: '#fbbf24',
  red: '#fb7185',
  violet: '#a78bfa',
  pink: '#f472b6',
}

const TEXT_MUTED = '#8a9db9'
const TEXT_SOFT = '#b6c6dd'
const AXIS_LINE = 'rgba(126, 160, 214, 0.18)'
const SPLIT_LINE = 'rgba(126, 160, 214, 0.08)'

const axisLabel = { color: TEXT_MUTED, fontSize: 14 }
const nameStyle = { color: '#6f84a4', fontSize: 14 }

const legendStyle = {
  top: 0,
  right: 4,
  icon: 'roundRect',
  itemWidth: 10,
  itemHeight: 10,
  itemGap: 18,
  textStyle: { color: '#9fb2cd', fontSize: 14 },
}

function baseTooltip(trigger = 'axis') {
  const cfg = {
    trigger,
    backgroundColor: 'rgba(8, 15, 28, 0.95)',
    borderColor: 'rgba(122, 162, 224, 0.3)',
    borderWidth: 1,
    padding: [10, 14],
    textStyle: { color: '#e7eefb', fontSize: 14 },
    confine: true,
    extraCssText:
      'border-radius:10px;box-shadow:0 16px 40px rgba(0,0,0,.5);backdrop-filter:blur(8px);',
  }
  if (trigger === 'axis') {
    cfg.axisPointer = { type: 'shadow', shadowStyle: { color: 'rgba(102, 192, 244, 0.06)' } }
  }
  return cfg
}

function ttRow(color, label, value) {
  const dot = color ? `<span class="tt-dot" style="background:${color}"></span>` : ''
  return `<div class="tt-row">${dot}<span>${label}</span><b>${value}</b></div>`
}

function vGradient(top, bottom) {
  return {
    type: 'linear',
    x: 0,
    y: 0,
    x2: 0,
    y2: 1,
    colorStops: [
      { offset: 0, color: top },
      { offset: 1, color: bottom },
    ],
  }
}

function hGradient(from, to) {
  return {
    type: 'linear',
    x: 0,
    y: 0,
    x2: 1,
    y2: 0,
    colorStops: [
      { offset: 0, color: from },
      { offset: 1, color: to },
    ],
  }
}

/* ==========================================================================
   Overview
   ========================================================================== */

export function monthlyTrendOption(timeline) {
  const rows = timeline.monthly
  return {
    grid: { left: 10, right: 14, top: 46, bottom: 52, containLabel: true },
    legend: { ...legendStyle, data: ['评论数', '好评率'] },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const r = rows[params[0].dataIndex]
        return [
          `<div class="tt-title">${esc(r.month)}</div>`,
          ttRow(C.blue, '评论数', fmtInt(r.review_count)),
          ttRow(C.green, '正面评论', fmtInt(r.positive_count)),
          ttRow(C.red, '负面评论', fmtInt(r.negative_count)),
          ttRow(C.amber, '好评率', fmtPct(r.positive_rate)),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: rows.map((r) => r.month),
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
      axisLabel: { ...axisLabel, margin: 12, hideOverlap: true },
    },
    yAxis: [
      {
        type: 'value',
        axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
        splitLine: { lineStyle: { color: SPLIT_LINE } },
      },
      {
        type: 'value',
        min: 60,
        max: 100,
        interval: 10,
        axisLabel: { ...axisLabel, formatter: '{value}%' },
        splitLine: { show: false },
      },
    ],
    dataZoom: [
      { type: 'inside', start: 0, end: 100 },
      {
        type: 'slider',
        height: 16,
        bottom: 10,
        borderColor: 'transparent',
        backgroundColor: 'rgba(126, 160, 214, 0.06)',
        fillerColor: 'rgba(77, 181, 255, 0.18)',
        handleStyle: { color: C.blue, borderColor: C.blue },
        textStyle: { color: '#7388a8', fontSize: 14 },
        dataBackground: {
          lineStyle: { color: 'rgba(77, 181, 255, 0.3)' },
          areaStyle: { color: 'rgba(77, 181, 255, 0.08)' },
        },
        selectedDataBackground: {
          lineStyle: { color: C.blue },
          areaStyle: { color: 'rgba(77, 181, 255, 0.18)' },
        },
      },
    ],
    series: [
      {
        name: '评论数',
        type: 'bar',
        barMaxWidth: 16,
        data: rows.map((r) => r.review_count),
        itemStyle: {
          borderRadius: [3, 3, 0, 0],
          color: vGradient('#56bbff', 'rgba(56, 160, 240, 0.14)'),
        },
        emphasis: { itemStyle: { color: '#8fd4ff' } },
        markPoint: {
          symbol: 'pin',
          symbolSize: 46,
          symbolOffset: [0, -10],
          itemStyle: { color: '#66c0f4', shadowBlur: 12, shadowColor: 'rgba(102,192,244,.5)' },
          label: { color: '#05121f', fontSize: 14, fontWeight: 700, formatter: (p) => fmtCompact(p.value) },
          data: [{ type: 'max', name: '峰值' }],
        },
      },
      {
        name: '好评率',
        type: 'line',
        yAxisIndex: 1,
        smooth: 0.35,
        showSymbol: false,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2.2, color: C.amber },
        itemStyle: { color: C.amber, borderColor: '#0b1322', borderWidth: 2 },
        emphasis: { focus: 'series' },
        data: rows.map((r) => Number((r.positive_rate * 100).toFixed(2))),
      },
    ],
  }
}

export function yearlyOption(timeline) {
  const rows = timeline.yearly
  return {
    grid: { left: 6, right: 8, top: 46, bottom: 4, containLabel: true },
    legend: { ...legendStyle, right: 0, itemGap: 10, data: ['正面评论', '负面评论', '好评率'] },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const r = rows[params[0].dataIndex]
        return [
          `<div class="tt-title">${esc(r.year)} 年</div>`,
          ttRow(C.green, '正面评论', fmtInt(r.positive_count)),
          ttRow(C.red, '负面评论', fmtInt(r.negative_count)),
          ttRow(C.blue, '评论总数', fmtInt(r.review_count)),
          ttRow(C.amber, '好评率', fmtPct(r.positive_rate)),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: rows.map((r) => r.year),
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
      axisLabel: { ...axisLabel, margin: 10 },
    },
    yAxis: [
      {
        type: 'value',
        axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
        splitLine: { lineStyle: { color: SPLIT_LINE } },
      },
      {
        type: 'value',
        min: 80,
        max: 100,
        interval: 5,
        axisLabel: { ...axisLabel, formatter: '{value}%' },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '正面评论',
        type: 'bar',
        stack: 'total',
        barMaxWidth: 26,
        itemStyle: { color: vGradient('#34d399', 'rgba(52, 211, 153, 0.55)') },
        emphasis: { itemStyle: { color: '#6ee7b7' } },
        data: rows.map((r) => r.positive_count),
      },
      {
        name: '负面评论',
        type: 'bar',
        stack: 'total',
        barMaxWidth: 26,
        itemStyle: { color: vGradient('#fb7185', 'rgba(251, 113, 133, 0.62)'), borderRadius: [4, 4, 0, 0] },
        emphasis: { itemStyle: { color: '#fda4af' } },
        data: rows.map((r) => r.negative_count),
      },
      {
        name: '好评率',
        type: 'line',
        yAxisIndex: 1,
        smooth: 0.3,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2.2, color: C.amber },
        itemStyle: { color: C.amber, borderColor: '#0b1322', borderWidth: 2 },
        data: rows.map((r) => Number((r.positive_rate * 100).toFixed(2))),
      },
    ],
  }
}

export function topGamesOption(topGames, limit = 10) {
  const sorted = [...topGames].slice(0, limit).reverse()
  const names = sorted.map((g) => displayName(g))
  return {
    grid: { left: 6, right: 44, top: 42, bottom: 4, containLabel: true },
    legend: { ...legendStyle, data: ['正面评论', '负面评论'] },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const g = sorted[params[0].dataIndex]
        return [
          `<div class="tt-title">${esc(displayName(g))}${nameStatusSuffix(g)}</div>`,
          ttRow(C.green, '正面评论', fmtInt(g.positive_count)),
          ttRow(C.red, '负面评论', fmtInt(g.negative_count)),
          ttRow(C.blue, '评论总数', fmtInt(g.review_count)),
          ttRow(C.amber, '好评率', fmtPct(g.positive_rate)),
          ttRow(C.violet, '平均游玩时长', g.avg_playtime_hours == null ? '—' : `${fmtHours(g.avg_playtime_hours)} h`),
          `<div class="tt-hint">App ID ${esc(g.item_id)}${g.genre_primary ? ` · ${esc(g.genre_primary)}` : ' · 类型未知'}</div>`,
        ].join('')
      },
    },
    xAxis: {
      type: 'value',
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    yAxis: {
      type: 'category',
      data: names,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: TEXT_SOFT, fontSize: 14, width: 195, overflow: 'truncate' },
    },
    series: [
      {
        name: '正面评论',
        type: 'bar',
        stack: 'reviews',
        barWidth: 13,
        itemStyle: { color: hGradient('rgba(52, 211, 153, 0.55)', '#34d399') },
        emphasis: { itemStyle: { color: '#6ee7b7' } },
        data: sorted.map((g) => g.positive_count),
      },
      {
        name: '负面评论',
        type: 'bar',
        stack: 'reviews',
        barWidth: 13,
        itemStyle: { color: hGradient('#fb7185', '#f43f5e'), borderRadius: [0, 4, 4, 0] },
        emphasis: { itemStyle: { color: '#fda4af' } },
        data: sorted.map((g) => g.negative_count),
      },
    ],
  }
}

/* ==========================================================================
   Ranking
   ========================================================================== */

export function rankingBarOption(rows, dim) {
  const sorted = [...rows].reverse()
  const names = sorted.map((r) => displayName(r))
  const isPct = dim.fmt === 'pct'
  const isHours = dim.fmt === 'hours'
  const values = sorted.map((r) => {
    if (isPct) return Number((r.positive_rate * 100).toFixed(2))
    if (isHours) return r.avg_playtime_hours == null ? 0 : Number(r.avg_playtime_hours.toFixed(2))
    return r.review_count
  })
  const palette = {
    blue: ['#2c8fe0', '#66c8ff'],
    green: ['#0f9f7a', '#34d399'],
    red: ['#d94a60', '#fb7185'],
    amber: ['#c98a12', '#fbbf24'],
  }[dim.accent] || ['#2c8fe0', '#66c8ff']

  return {
    grid: { left: 8, right: isPct ? 56 : 64, top: 8, bottom: 4, containLabel: true },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const r = sorted[params[0].dataIndex]
        return [
          `<div class="tt-title">#${r.rank} ${esc(displayName(r))}${nameStatusSuffix(r)}</div>`,
          ttRow(C.blue, '评论数', fmtInt(r.review_count)),
          ttRow(C.green, '好评率', fmtPct(r.positive_rate)),
          ttRow(C.red, '负面评论', fmtInt(r.negative_count)),
          ttRow(C.amber, '平均游玩时长', r.avg_playtime_hours == null ? '—' : `${fmtHours(r.avg_playtime_hours)} h`),
          `<div class="tt-hint">App ID ${esc(r.item_id)}${r.genre_primary ? ` · ${esc(r.genre_primary)}` : ' · 类型未知'} · 样本 ${fmtInt(r.user_playtime_records)} 条交互</div>`,
        ].join('')
      },
    },
    xAxis: {
      type: 'value',
      max: isPct ? 100 : undefined,
      axisLabel: {
        ...axisLabel,
        formatter: isPct ? '{value}%' : isHours ? '{value}h' : (v) => fmtCompact(v),
      },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    yAxis: {
      type: 'category',
      data: names,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: TEXT_SOFT, fontSize: 14, width: 215, overflow: 'truncate' },
    },
    series: [
      {
        type: 'bar',
        barWidth: 11,
        data: values,
        itemStyle: {
          borderRadius: [0, 4, 4, 0],
          color: hGradient(palette[0], palette[1]),
        },
        emphasis: { itemStyle: { color: '#ffffff' } },
        label: {
          show: true,
          position: 'right',
          color: '#9fb2cd',
          fontSize: 14,
          formatter: (p) => {
            if (isPct) return `${Number(p.value).toFixed(1)}%`
            if (isHours) return `${fmtHours(p.value)}h`
            return fmtInt(p.value)
          },
        },
      },
    ],
  }
}

/* ==========================================================================
   Playtime
   ========================================================================== */

export function playtimeOverallOption(buckets) {
  return {
    grid: { left: 8, right: 14, top: 34, bottom: 4, containLabel: true },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const b = buckets[params[0].dataIndex]
        return [
          `<div class="tt-title">累计游玩时长 ${esc(b.label)}</div>`,
          ttRow(C.blue, '交互记录数', fmtInt(b.record_count)),
          ttRow(C.cyan, '占全部记录', fmtPct(b.share)),
          `<div class="tt-hint">区间左闭右开；0 小时记录计入 0-1h</div>`,
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: buckets.map((b) => b.label),
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
      axisLabel: { ...axisLabel, margin: 10 },
    },
    yAxis: {
      type: 'value',
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 34,
        data: buckets.map((b, i) => ({
          value: b.record_count,
          itemStyle: {
            borderRadius: [5, 5, 0, 0],
            color: vGradient(
              i === 0 ? '#66c8ff' : i >= 5 ? '#a78bfa' : '#4db5ff',
              i === 0 ? 'rgba(77, 181, 255, 0.2)' : 'rgba(77, 181, 255, 0.1)',
            ),
          },
          label: {
            show: true,
            position: 'top',
            color: '#a9bdd8',
            fontSize: 14,
            formatter: () => fmtPct(b.share, 1),
          },
        })),
        emphasis: { itemStyle: { color: '#8fd4ff' } },
      },
    ],
  }
}

export function recommendByPlaytimeOption(rel) {
  const buckets = rel.buckets
  return {
    grid: { left: 8, right: 14, top: 40, bottom: 4, containLabel: true },
    legend: { ...legendStyle, data: ['匹配评论数', '推荐率'] },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const b = buckets[params[0].dataIndex]
        return [
          `<div class="tt-title">累计游玩时长 ${esc(b.bucket)}</div>`,
          ttRow(C.blue, '匹配评论数', fmtInt(b.review_count)),
          ttRow(C.green, '正面评论', fmtInt(b.positive_count)),
          ttRow(C.red, '负面评论', fmtInt(b.negative_count)),
          ttRow(C.amber, '推荐率', fmtPct(b.positive_rate)),
          ttRow(C.violet, '占匹配评论', fmtPct(b.share_of_matched_reviews)),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: buckets.map((b) => b.bucket),
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
      axisLabel: { ...axisLabel, margin: 10 },
    },
    yAxis: [
      {
        type: 'value',
        axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
        splitLine: { lineStyle: { color: SPLIT_LINE } },
      },
      {
        type: 'value',
        min: 55,
        max: 100,
        interval: 15,
        axisLabel: { ...axisLabel, formatter: '{value}%' },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '匹配评论数',
        type: 'bar',
        barMaxWidth: 26,
        itemStyle: { color: vGradient('#4db5ff', 'rgba(77, 181, 255, 0.16)'), borderRadius: [4, 4, 0, 0] },
        data: buckets.map((b) => b.review_count),
      },
      {
        name: '推荐率',
        type: 'line',
        yAxisIndex: 1,
        smooth: 0.3,
        symbol: 'circle',
        symbolSize: 7,
        lineStyle: { width: 2.4, color: C.amber },
        itemStyle: { color: C.amber, borderColor: '#0b1322', borderWidth: 2 },
        label: {
          show: true,
          position: 'top',
          distance: 6,
          color: '#fcd34d',
          fontSize: 14,
          formatter: (p) => `${Number(p.value).toFixed(1)}%`,
        },
        data: buckets.map((b) => Number((b.positive_rate * 100).toFixed(1))),
      },
    ],
  }
}

export function libraryDistOption(list) {
  return {
    grid: { left: 6, right: 10, top: 28, bottom: 4, containLabel: true },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const r = list[params[0].dataIndex]
        return [
          `<div class="tt-title">游戏库规模 ${esc(r.label)} 款</div>`,
          ttRow(C.violet, '用户数', fmtInt(r.user_count)),
          ttRow(C.blue, '占比', fmtPct(r.share)),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: list.map((r) => r.label),
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
      axisLabel: { ...axisLabel, margin: 10, interval: 0, fontSize: 14, rotate: 28 },
    },
    yAxis: {
      type: 'value',
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 30,
        data: list.map((r) => ({
          value: r.user_count,
          label: {
            show: true,
            position: 'top',
            color: '#a9bdd8',
            fontSize: 14,
            formatter: () => fmtPct(r.share, 1),
          },
        })),
        itemStyle: { borderRadius: [5, 5, 0, 0], color: vGradient('#a78bfa', 'rgba(167, 139, 250, 0.16)') },
        emphasis: { itemStyle: { color: '#c4b5fd' } },
      },
    ],
  }
}

export function reviewCountDistOption(list, totalUsers) {
  const palette = ['#4db5ff', '#22d3ee', '#a78bfa', '#f472b6']
  return {
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const r = list[p.dataIndex]
        return [
          `<div class="tt-title">评论 ${esc(r.label)} 条</div>`,
          ttRow(p.color, '用户数', fmtInt(r.user_count)),
          ttRow(C.blue, '占评论用户', fmtPct(r.share)),
        ].join('')
      },
    },
    legend: {
      bottom: 0,
      left: 'center',
      icon: 'circle',
      itemWidth: 8,
      itemHeight: 8,
      itemGap: 12,
      textStyle: { color: '#9fb2cd', fontSize: 14 },
      formatter: (name) => {
        const r = list.find((x) => x.label === name)
        return `${name} 条 · ${r ? fmtPct(r.share, 1) : ''}`
      },
    },
    title: {
      text: fmtInt(totalUsers),
      subtext: '评论用户',
      left: 'center',
      top: '34%',
      itemGap: 2,
      textStyle: { color: '#eef5ff', fontSize: 22, fontWeight: 700 },
      subtextStyle: { color: TEXT_MUTED, fontSize: 14 },
    },
    series: [
      {
        type: 'pie',
        radius: ['52%', '74%'],
        center: ['50%', '43%'],
        avoidLabelOverlap: true,
        padAngle: 2,
        itemStyle: { borderRadius: 4, borderColor: '#0d1626', borderWidth: 2 },
        label: { show: false },
        labelLine: { show: false },
        emphasis: { scale: true, scaleSize: 5 },
        color: palette,
        data: list.map((r) => ({ name: r.label, value: r.user_count })),
      },
    ],
  }
}

export function userPlaytimeDistOption(list) {
  return {
    grid: { left: 6, right: 10, top: 30, bottom: 6, containLabel: true },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const r = list[params[0].dataIndex]
        return [
          `<div class="tt-title">用户累计游玩时长 ${esc(r.label)}</div>`,
          ttRow(C.cyan, '用户数', fmtInt(r.user_count)),
          ttRow(C.blue, '占全部用户', fmtPct(r.share)),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: list.map((r) => r.label),
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
      axisLabel: { ...axisLabel, margin: 12, interval: 0, fontSize: 14, rotate: 36 },
    },
    yAxis: {
      type: 'value',
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 26,
        data: list.map((r) => ({
          value: r.user_count,
          label: {
            show: true,
            position: 'top',
            color: '#a9bdd8',
            fontSize: 14,
            formatter: () => fmtPct(r.share, 1),
          },
        })),
        itemStyle: { borderRadius: [5, 5, 0, 0], color: vGradient('#22d3ee', 'rgba(34, 211, 238, 0.14)') },
        emphasis: { itemStyle: { color: '#67e8f9' } },
      },
    ],
  }
}

/* ==========================================================================
   Text analysis
   ========================================================================== */

export function wordCloudOption(words, mode = 'all') {
  const palettes = {
    all: ['#66c0f4', '#4db5ff', '#7dd3fc', '#5eead4', '#a78bfa', '#fbbf24', '#f472b6', '#93c5fd'],
    pos: ['#34d399', '#2dd4bf', '#6ee7b7', '#86efac', '#5eead4', '#22d3ee'],
    neg: ['#fb7185', '#f87171', '#fda4af', '#fca5a5', '#f97316', '#fecaca'],
  }
  const palette = palettes[mode] || palettes.all
  const list = words.slice(0, 100)
  return {
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const d = p.data
        const rows = [
          `<div class="tt-title">${esc(d.word)}</div>`,
          ttRow(p.color, '词频', fmtInt(d.count)),
          ttRow(C.blue, '出现评论数', fmtInt(d.docFreq)),
        ]
        if (d.pos != null && d.neg != null) {
          rows.push(ttRow(C.green, '正面评论提及', fmtInt(d.pos)))
          rows.push(ttRow(C.red, '负面评论提及', fmtInt(d.neg)))
        }
        return rows.join('')
      },
    },
    series: [
      {
        type: 'wordCloud',
        shape: 'circle',
        left: 'center',
        top: 'center',
        width: '96%',
        height: '94%',
        sizeRange: [18, 78],
        rotationRange: [0, 0],
        rotationStep: 0,
        gridSize: 8,
        drawOutOfBound: false,
        shrinkToFit: true,
        layoutAnimation: true,
        textStyle: {
          fontFamily: '"Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif',
          fontWeight: 700,
        },
        emphasis: {
          textStyle: {
            color: '#ffffff',
            textShadowBlur: 16,
            textShadowColor: 'rgba(102, 192, 244, 0.8)',
          },
        },
        data: list.map((w, i) => ({
          name: w.word,
          value: w.count,
          word: w.word,
          count: w.count,
          docFreq: w.doc_frequency,
          pos: w.positive_count,
          neg: w.negative_count,
          textStyle: { color: palette[i % palette.length] },
        })),
      },
    ],
  }
}

export function wordBarOption(list, colorFrom, colorTo, limit = 15) {
  const rows = list.slice(0, limit).reverse()
  return {
    grid: { left: 4, right: 42, top: 6, bottom: 4, containLabel: true },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const w = rows[params[0].dataIndex]
        const rows2 = [
          `<div class="tt-title">${esc(w.word)}</div>`,
          ttRow(colorTo, '词频（提及次数）', fmtInt(w.count)),
          ttRow(C.blue, '出现评论数', fmtInt(w.doc_frequency)),
        ]
        if (w.pos != null && w.neg != null) {
          rows2.push(ttRow(C.green, '正面评论提及', fmtInt(w.pos)))
          rows2.push(ttRow(C.red, '负面评论提及', fmtInt(w.neg)))
        }
        return rows2.join('')
      },
    },
    xAxis: {
      type: 'value',
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    yAxis: {
      type: 'category',
      data: rows.map((w) => w.word),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#c3d2e8', fontSize: 14, fontWeight: 500 },
    },
    series: [
      {
        type: 'bar',
        barWidth: 10,
        data: rows.map((w) => w.count),
        itemStyle: { borderRadius: [0, 4, 4, 0], color: hGradient(colorFrom, colorTo) },
        emphasis: { itemStyle: { color: '#ffffff' } },
        label: {
          show: true,
          position: 'right',
          color: '#9fb2cd',
          fontSize: 14,
          formatter: (p) => fmtCompact(p.value),
        },
      },
    ],
  }
}

export function distinctiveOption(comparison) {
  const pos = comparison.positive_distinctive.slice(0, 10)
  const neg = comparison.negative_distinctive.slice(0, 10)
  // 类目轴从下往上绘制：底部为最负面词，顶部为最正面词
  const rows = [...neg, ...pos.slice().reverse()]
  return {
    grid: { left: 4, right: 26, top: 34, bottom: 54, containLabel: true },
    legend: { ...legendStyle, data: ['负面提及', '正面提及'] },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const r = rows[params[0].dataIndex]
        const lift = r.lift_vs_overall_positive_rate
        return [
          `<div class="tt-title">${esc(r.word)}</div>`,
          ttRow(C.green, '正面评论提及', fmtInt(r.positive_count)),
          ttRow(C.red, '负面评论提及', fmtInt(r.negative_count)),
          ttRow(C.blue, '提及正率', fmtPct(r.positive_share_in_mentions, 1)),
          ttRow(C.amber, '相对整体正率差值', `${lift > 0 ? '+' : ''}${(lift * 100).toFixed(1)} pp`),
          `<div class="tt-hint">文档频次 ${fmtInt(r.doc_frequency_total)} · 整体正率 ${fmtPct(comparison.overall_positive_rate)}</div>`,
        ].join('')
      },
    },
    xAxis: {
      type: 'value',
      name: '提及次数（左：负面 / 右：正面）',
      nameLocation: 'middle',
      nameGap: 32,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(Math.abs(v)) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    yAxis: {
      type: 'category',
      data: rows.map((r) => r.word),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#c3d2e8', fontSize: 14 },
    },
    series: [
      {
        name: '负面提及',
        type: 'bar',
        stack: 'mentions',
        barWidth: 13,
        data: rows.map((r) => ({
          value: -r.negative_count,
          label: {
            show: r.negative_count >= 20,
            position: 'insideLeft',
            color: '#2a0912',
            fontWeight: 700,
            fontSize: 14,
            formatter: () => fmtInt(r.negative_count),
          },
          itemStyle: {
            color: hGradient('#fb7185', 'rgba(251, 113, 133, 0.45)'),
            borderRadius: [4, 0, 0, 4],
          },
        })),
      },
      {
        name: '正面提及',
        type: 'bar',
        stack: 'mentions',
        barWidth: 13,
        data: rows.map((r) => ({
          value: r.positive_count,
          label: {
            show: r.positive_count >= 20,
            position: 'right',
            color: '#86efac',
            fontSize: 14,
            formatter: () => fmtInt(r.positive_count),
          },
          itemStyle: {
            color: hGradient('rgba(52, 211, 153, 0.45)', '#34d399'),
            borderRadius: [0, 4, 4, 0],
          },
        })),
      },
    ],
  }
}

/* ==========================================================================
   Games explorer
   ========================================================================== */

export function scatterGamesOption(games) {
  const points = games.filter((g) => g.review_count >= 20)
  const data = points.map((g) => {
    const pt = g.user_playtime_avg_hours
    return {
      value: [g.review_count, g.positive_rate, pt == null ? 0 : pt],
      name: displayName(g),
      statusSuffix: nameStatusSuffix(g),
      itemId: g.item_id,
      positiveCount: g.positive_count,
      negativeCount: g.negative_count,
      playtime: pt,
      genre: g.genre_primary,
      records: g.user_item_records,
    }
  })
  return {
    grid: { left: 56, right: 74, top: 34, bottom: 54, containLabel: true },
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const d = p.data
        return [
          `<div class="tt-title">${esc(d.name)}${d.statusSuffix || ''}</div>`,
          ttRow(p.color, '评论数', fmtInt(d.value[0])),
          ttRow(C.amber, '好评率', fmtPct(d.value[1])),
          ttRow(C.blue, '正面 / 负面', `${fmtInt(d.positiveCount)} / ${fmtInt(d.negativeCount)}`),
          ttRow(C.violet, '平均游玩时长', d.playtime == null ? '无交互记录' : `${fmtHours(d.playtime)} h`),
          `<div class="tt-hint">App ID ${esc(d.itemId)}${d.genre ? ` · ${esc(d.genre)}` : ' · 类型未知'} · ${fmtInt(d.records)} 条用户-游戏记录</div>`,
        ].join('')
      },
    },
    xAxis: {
      type: 'log',
      min: 10,
      name: '评论数（对数轴）',
      nameLocation: 'middle',
      nameGap: 34,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
      axisLine: { lineStyle: { color: AXIS_LINE } },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 1,
      interval: 0.2,
      name: '好评率',
      nameLocation: 'middle',
      nameGap: 44,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: (v) => `${Math.round(v * 100)}%` },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    visualMap: {
      type: 'continuous',
      dimension: 1,
      min: 0.4,
      max: 1,
      orient: 'vertical',
      right: 2,
      top: 'center',
      itemWidth: 10,
      itemHeight: 110,
      calculable: true,
      precision: 2,
      text: ['高好评率', '低好评率'],
      textGap: 8,
      textStyle: { color: '#8a9db9', fontSize: 14 },
      inRange: { color: ['#fb7185', '#f59e0b', '#34d399'] },
      formatter: (v) => `${Math.round(v * 100)}%`,
    },
    series: [
      {
        type: 'scatter',
        data,
        symbolSize: (val) => {
          const hours = Number(val[2]) || 0
          return Math.min(26, 7 + Math.sqrt(hours) * 1.15)
        },
        itemStyle: {
          opacity: 0.82,
          borderColor: 'rgba(255, 255, 255, 0.22)',
          borderWidth: 0.6,
        },
        emphasis: {
          scale: 1.35,
          itemStyle: { opacity: 1, borderColor: '#ffffff', borderWidth: 1.2 },
        },
      },
    ],
  }
}

export function reviewVolumeOption(games) {
  const buckets = [
    { label: '1', lo: 1, hi: 1 },
    { label: '2-4', lo: 2, hi: 4 },
    { label: '5-19', lo: 5, hi: 19 },
    { label: '20-49', lo: 20, hi: 49 },
    { label: '50-99', lo: 50, hi: 99 },
    { label: '100+', lo: 100, hi: Infinity },
  ]
  const totalWithReviews = games.filter((g) => g.review_count > 0).length
  const rows = buckets.map((b) => ({
    label: b.label,
    count: games.filter((g) => g.review_count >= b.lo && g.review_count <= b.hi).length,
  }))
  return {
    grid: { left: 6, right: 10, top: 30, bottom: 50, containLabel: true },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const r = rows[params[0].dataIndex]
        return [
          `<div class="tt-title">评论数 ${esc(r.label)} 条的游戏</div>`,
          ttRow(C.violet, '游戏数', fmtInt(r.count)),
          ttRow(C.blue, '占有评论游戏', fmtPct(r.count / Math.max(totalWithReviews, 1))),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      name: '评论数区间',
      nameLocation: 'middle',
      nameGap: 34,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      data: rows.map((r) => r.label),
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
      axisLabel: { ...axisLabel, margin: 10 },
    },
    yAxis: {
      type: 'value',
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 32,
        data: rows.map((r) => ({
          value: r.count,
          label: {
            show: true,
            position: 'top',
            color: '#a9bdd8',
            fontSize: 14,
            formatter: () => fmtInt(r.count),
          },
        })),
        itemStyle: { borderRadius: [5, 5, 0, 0], color: vGradient('#a78bfa', 'rgba(167, 139, 250, 0.15)') },
        emphasis: { itemStyle: { color: '#c4b5fd' } },
      },
    ],
  }
}

/* ==========================================================================
   Genre & Price
   ========================================================================== */

export function genreBarOption(distribution) {
  return {
    grid: { left: 8, right: 16, top: 42, bottom: 64, containLabel: true },
    legend: { ...legendStyle, data: ['游戏数', '平均好评率'] },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const g = distribution[params[0].dataIndex]
        return [
          `<div class="tt-title">${esc(g.genre)}</div>`,
          ttRow(C.violet, '游戏数', fmtInt(g.game_count)),
          ttRow(C.blue, '评论总数', fmtInt(g.reviews_total)),
          ttRow(C.cyan, '有评论游戏', fmtInt(g.games_with_reviews)),
          ttRow(C.green, '平均好评率', g.avg_positive_rate == null ? '—' : fmtPct(g.avg_positive_rate)),
          ttRow(C.amber, '平均评论数 / 游戏', fmtInt(g.avg_reviews_per_game)),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: distribution.map((g) => g.genre),
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
      axisLabel: { ...axisLabel, rotate: 42, margin: 14, interval: 0, fontSize: 14 },
    },
    yAxis: [
      {
        type: 'value',
        axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
        splitLine: { lineStyle: { color: SPLIT_LINE } },
      },
      {
        type: 'value',
        min: 50,
        max: 100,
        interval: 10,
        axisLabel: { ...axisLabel, formatter: '{value}%' },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '游戏数',
        type: 'bar',
        barMaxWidth: 22,
        data: distribution.map((g) => g.game_count),
        itemStyle: { borderRadius: [4, 4, 0, 0], color: vGradient('#a78bfa', 'rgba(167, 139, 250, 0.14)') },
        emphasis: { itemStyle: { color: '#c4b5fd' } },
      },
      {
        name: '平均好评率',
        type: 'line',
        yAxisIndex: 1,
        connectNulls: false,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2, color: C.green },
        itemStyle: { color: C.green, borderColor: '#0b1322', borderWidth: 1.5 },
        data: distribution.map((g) =>
          g.avg_positive_rate == null ? null : Number((g.avg_positive_rate * 100).toFixed(1)),
        ),
      },
    ],
  }
}

export function priceBucketOption(buckets) {
  return {
    grid: { left: 8, right: 14, top: 34, bottom: 4, containLabel: true },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const b = buckets[params[0].dataIndex]
        return [
          `<div class="tt-title">包内折扣价 ${esc(b.label)}</div>`,
          ttRow(C.amber, '游戏数', fmtInt(b.game_count)),
          ttRow(C.blue, '占比', fmtPct(b.share, 1)),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: buckets.map((b) => b.label),
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
      axisLabel: { ...axisLabel, margin: 10 },
    },
    yAxis: {
      type: 'value',
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 34,
        data: buckets.map((b) => ({
          value: b.game_count,
          label: {
            show: true,
            position: 'top',
            color: '#a9bdd8',
            fontSize: 14,
            formatter: () => fmtInt(b.game_count),
          },
        })),
        itemStyle: { borderRadius: [5, 5, 0, 0], color: vGradient('#fbbf24', 'rgba(251, 191, 36, 0.14)') },
        emphasis: { itemStyle: { color: '#fde68a' } },
      },
    ],
  }
}

/* ==========================================================================
   Data quality
   ========================================================================== */

export function qualityFunnelOption(dq, overview) {
  const c = dq.cleaning.reviews
  const j = dq.joining
  const dated = overview?.time?.dated_reviews ?? 0
  const rows = [
    { name: '原始评论', value: c.raw_records, desc: 'JSON Lines 解析出的全部评论记录' },
    { name: '去重后评论', value: c.final_records, desc: `按用户+游戏+日期+正文签名去重 ${fmtInt(c.dropped_duplicates)} 条` },
    { name: '含正文评论', value: c.has_text_records, desc: `清洗后空正文 ${fmtInt(c.empty_text_after_clean)} 条保留但不参与文本分析` },
    { name: '带日期评论', value: dated, desc: '剔除缺少年份、无法可靠还原日期的评论' },
    { name: '匹配交互记录', value: j.review_user_item_matched, desc: '可按 (user_id, item_id) 关联到用户游玩时长' },
  ]
  const descMap = Object.fromEntries(rows.map((r) => [r.name, r.desc]))
  const colors = ['#1f62b0', '#2279c9', '#2b92df', '#3aa9ee', '#5fc4f7']
  return {
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const row = rows.find((r) => r.name === p.name)
        return [
          `<div class="tt-title">${esc(p.name)}</div>`,
          ttRow(C.blue, '记录数', fmtInt(p.value)),
          ttRow(C.cyan, '占原始评论', fmtPct(p.value / Math.max(c.raw_records, 1))),
          `<div class="tt-hint">${esc(row?.desc || '')}</div>`,
        ].join('')
      },
    },
    series: [
      {
        type: 'funnel',
        left: '6%',
        right: '6%',
        top: 12,
        bottom: 12,
        minSize: '34%',
        gap: 3,
        sort: 'none',
        label: {
          show: true,
          position: 'inside',
          color: '#f2f8ff',
          fontSize: 14,
          lineHeight: 17,
          formatter: (p) => {
            const row = rows.find((r) => r.name === p.name)
            return `{n|${p.name}}  {v|${fmtInt(p.value)}}\n{s|${fmtPct(row.value / Math.max(c.raw_records, 1), 1)} 留存}`
          },
          rich: {
            n: { fontSize: 14, color: '#eaf4ff', fontWeight: 600 },
            v: { fontSize: 14, color: '#ffffff', fontWeight: 700 },
            s: { fontSize: 14, color: 'rgba(230, 244, 255, 0.72)' },
          },
        },
        itemStyle: { borderColor: 'rgba(7, 13, 24, 0.8)', borderWidth: 2 },
        emphasis: { label: { fontSize: 14 } },
        data: rows.map((r, i) => ({
          name: r.name,
          value: r.value,
          itemStyle: { color: colors[i] },
        })),
      },
    ],
  }
}

export function coverageOption(dq) {
  const j = dq.joining
  const rows = [
    {
      name: '评论用户存在于交互文件',
      rate: j.review_users_in_items_rate,
      detail: `${fmtInt(j.review_users_in_items_file)} / ${fmtInt(j.unique_review_users)} 位评论用户`,
    },
    {
      name: '评论 ↔ 用户-游戏交互匹配',
      rate: j.review_user_item_match_rate,
      detail: `${fmtInt(j.review_user_item_matched)} / ${fmtInt(j.reviews_total)} 条评论`,
    },
    {
      name: '评论游戏名称覆盖',
      rate: j.reviews_name_coverage,
      detail: `${fmtInt(j.reviews_name_known)} / ${fmtInt(j.reviews_total)} 条评论`,
    },
    {
      name: '评论游戏类型覆盖',
      rate: j.reviews_genre_coverage,
      detail: `${fmtInt(j.reviews_genre_known)} / ${fmtInt(j.reviews_total)} 条评论（仅捆绑包内）`,
    },
    {
      name: '评论所属捆绑包覆盖',
      rate: j.reviews_in_bundle_rate,
      detail: `${fmtInt(j.reviews_in_bundle)} / ${fmtInt(j.reviews_total)} 条评论`,
    },
  ].reverse()
  return {
    grid: { left: 8, right: 48, top: 10, bottom: 52, containLabel: true },
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const r = rows[p.dataIndex]
        return [
          `<div class="tt-title">${esc(r.name)}</div>`,
          ttRow(C.blue, '覆盖率', fmtPct(r.rate)),
          `<div class="tt-hint">${esc(r.detail)}</div>`,
        ].join('')
      },
    },
    xAxis: {
      type: 'value',
      max: 100,
      name: '覆盖率',
      nameLocation: 'middle',
      nameGap: 34,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: '{value}%' },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    yAxis: {
      type: 'category',
      data: rows.map((r) => r.name),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: TEXT_SOFT, fontSize: 14 },
    },
    series: [
      {
        type: 'bar',
        barWidth: 14,
        data: rows.map((r) => {
          const pct = Number((r.rate * 100).toFixed(2))
          return {
            value: pct,
            itemStyle: {
              borderRadius: [0, 5, 5, 0],
              color: hGradient(pct >= 70 ? 'rgba(52, 211, 153, 0.35)' : 'rgba(251, 191, 36, 0.35)', pct >= 70 ? '#34d399' : '#fbbf24'),
            },
            label: {
              show: true,
              position: 'right',
              color: pct >= 70 ? '#86efac' : '#fcd34d',
              fontSize: 14,
              fontWeight: 600,
              formatter: () => `${pct.toFixed(2)}%`,
            },
          }
        }),
      },
    ],
  }
}

// ================================================================== 评价可信度评分模型
/** 教学示例 A/B/C：原始好评率 vs 贝叶斯平滑 vs 可信度评分 */
export function trustDemoOption(cases) {
  const names = cases.map((c) => `案例 ${c.name}（${fmtInt(c.review_count)} 条）`)
  return {
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const c = cases[params[0].dataIndex]
        return [
          `<div class="tt-title">案例 ${esc(c.name)} · ${fmtInt(c.review_count)} 条评论</div>`,
          ttRow(C.blue, '原始好评率', fmtPct(c.positive_rate)),
          ttRow(C.green, '贝叶斯平滑好评率', fmtPct(c.bayesian_positive_rate)),
          ttRow(C.cyan, 'Wilson 95% CI', `${fmtPct(c.ci_low)} ~ ${fmtPct(c.ci_high)}（宽 ${fmtPct(c.ci_width)}）`),
          ttRow(C.amber, '可信度评分', fmtNum(c.trust_score, 2)),
        ].join('')
      },
    },
    legend: { ...legendStyle, data: ['原始好评率', '贝叶斯平滑好评率', '可信度评分'] },
    grid: { left: 16, right: 20, top: 46, bottom: 24, containLabel: true },
    xAxis: {
      type: 'category',
      data: names,
      axisLabel: { color: TEXT_SOFT, fontSize: 14 },
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
    },
    yAxis: [
      {
        type: 'value',
        min: 85,
        max: 101,
        name: '好评率',
        nameLocation: 'middle',
        nameGap: 44,
        nameTextStyle: { color: '#8a9db9', fontSize: 14 },
        axisLabel: { ...axisLabel, formatter: '{value}%' },
        splitLine: { lineStyle: { color: SPLIT_LINE } },
      },
      {
        type: 'value',
        min: 0,
        max: 100,
        name: '可信度评分',
        nameLocation: 'middle',
        nameGap: 44,
        nameTextStyle: { color: '#8a9db9', fontSize: 14 },
        axisLabel: { ...axisLabel, formatter: '{value}' },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '原始好评率',
        type: 'bar',
        barWidth: 26,
        itemStyle: { color: vGradient('rgba(77,181,255,.45)', C.blue), borderRadius: [5, 5, 0, 0] },
        label: { show: true, position: 'top', color: '#93d5ff', fontSize: 14, formatter: (p) => fmtPct(cases[p.dataIndex].positive_rate) },
        data: cases.map((c) => Number((c.positive_rate * 100).toFixed(2))),
      },
      {
        name: '贝叶斯平滑好评率',
        type: 'bar',
        barWidth: 26,
        itemStyle: { color: vGradient('rgba(52,211,153,.45)', C.green), borderRadius: [5, 5, 0, 0] },
        label: { show: true, position: 'top', color: '#86efac', fontSize: 14, formatter: (p) => fmtPct(cases[p.dataIndex].bayesian_positive_rate) },
        data: cases.map((c) => Number((c.bayesian_positive_rate * 100).toFixed(2))),
      },
      {
        name: '可信度评分',
        type: 'line',
        yAxisIndex: 1,
        symbolSize: 11,
        lineStyle: { color: C.amber, width: 2.5 },
        itemStyle: { color: C.amber },
        label: { show: true, position: 'bottom', color: '#fcd34d', fontSize: 14, formatter: (p) => fmtNum(cases[p.dataIndex].trust_score, 1) },
        data: cases.map((c) => c.trust_score),
      },
    ],
  }
}

/** 三套可信度排行榜的横向条形图 */
export function trustBoardOption(rows, cfgBoard) {
  const sorted = rows.slice().reverse()
  const vals = sorted.map((r) => r[cfgBoard.valueKey])
  const isPct = cfgBoard.fmt === 'pct'
  const minVal = isPct ? Math.max(0, Math.floor((Math.min(...vals) - 0.02) * 20) / 20) : Math.max(0, Math.floor((Math.min(...vals) - 3) / 5) * 5)
  return {
    grid: { left: 8, right: 66, top: 16, bottom: 42, containLabel: true },
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const r = sorted[p.dataIndex]
        return [
          `<div class="tt-title">${esc(displayName(r))}${nameStatusSuffix(r)}</div>`,
          ttRow(C.blue, '评论数', fmtInt(r.review_count)),
          ttRow(C.green, '原始好评率', fmtPct(r.positive_rate)),
          ttRow(C.cyan, '贝叶斯平滑好评率', fmtPct(r.bayesian_positive_rate)),
          ttRow(C.pink, 'Wilson 95% CI', `${fmtPct(r.ci_low)} ~ ${fmtPct(r.ci_high)}`),
          ttRow(C.amber, '可信度评分', fmtNum(r.trust_score, 2)),
          `<div class="tt-hint">原始榜 #${r.rank_raw} → 平滑榜 #${r.rank_bayesian} → 可信度榜 #${r.rank_trust}</div>`,
        ].join('')
      },
    },
    xAxis: {
      type: 'value',
      min: minVal,
      max: isPct ? 1 : 100,
      name: cfgBoard.axisName,
      nameLocation: 'middle',
      nameGap: 30,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: isPct ? (v) => `${(v * 100).toFixed(0)}%` : '{value}' },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    yAxis: {
      type: 'category',
      data: sorted.map((r, i) => `${sorted.length - i}. ${displayName(r)}`),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: TEXT_SOFT, fontSize: 14, width: 230, overflow: 'truncate' },
    },
    series: [
      {
        type: 'bar',
        barWidth: 13,
        data: sorted.map((r) => {
          const raw = r[cfgBoard.valueKey]
          const val = isPct ? Number((raw * 100).toFixed(2)) : Number(raw)
          return {
            value: val,
            itemStyle: { color: hGradient(cfgBoard.soft, cfgBoard.color), borderRadius: [0, 5, 5, 0] },
            label: {
              show: true,
              position: 'right',
              color: cfgBoard.color,
              fontSize: 14,
              fontWeight: 600,
              formatter: () => (isPct ? fmtPct(raw) : fmtNum(raw, 1)),
            },
          }
        }),
      },
    ],
  }
}

/** 样本量 × 贝叶斯平滑好评率散点图（气泡大小/颜色 = 可信度） */
export function trustScatterOption(games) {
  return {
    grid: { left: 10, right: 26, top: 24, bottom: 48, containLabel: true },
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const r = games[p.dataIndex]
        return [
          `<div class="tt-title">${esc(displayName(r))}${nameStatusSuffix(r)}</div>`,
          ttRow(C.blue, '评论数', fmtInt(r.review_count)),
          ttRow(C.green, '原始好评率', fmtPct(r.positive_rate)),
          ttRow(C.cyan, '贝叶斯平滑好评率', fmtPct(r.bayesian_positive_rate)),
          ttRow(C.pink, 'Wilson 95% CI', `${fmtPct(r.ci_low)} ~ ${fmtPct(r.ci_high)}`),
          ttRow(C.amber, '统计可靠性', fmtNum(r.reliability_score, 1)),
          ttRow(C.violet, '可信度评分', fmtNum(r.trust_score, 1)),
          `<div class="tt-hint">原始榜 #${r.rank_raw} → 平滑榜 #${r.rank_bayesian}</div>`,
        ].join('')
      },
    },
    visualMap: {
      min: 40,
      max: 100,
      dimension: 2,
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
      itemWidth: 14,
      itemHeight: 120,
      text: ['高可信', '低可信'],
      textStyle: { color: TEXT_SOFT, fontSize: 14 },
      inRange: { color: ['#fb7185', '#fbbf24', '#34d399'] },
    },
    xAxis: {
      type: 'log',
      min: 1,
      name: '评论数（对数轴，左侧为小样本区）',
      nameLocation: 'middle',
      nameGap: 30,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    yAxis: {
      type: 'value',
      min: 30,
      max: 101,
      name: '贝叶斯平滑好评率',
      nameLocation: 'middle',
      nameGap: 44,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: '{value}%' },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    series: [
      {
        type: 'scatter',
        symbolSize: (val) => Math.min(22, Math.max(6, 5 + Math.sqrt(val[3]) * 0.35)),
        data: games.map((r) => [r.review_count, Number((r.bayesian_positive_rate * 100).toFixed(2)),
                                r.trust_score, r.reliability_score]),
        itemStyle: { opacity: 0.62, borderColor: 'rgba(255,255,255,.16)', borderWidth: 0.5 },
      },
    ],
  }
}

/** 统计可靠性等级分布环形图 */
export function trustTierOption(tierCounts) {
  const rows = [
    { name: '高可靠（≥85）', value: tierCounts.high, color: C.green },
    { name: '中等可靠（70~85）', value: tierCounts.medium, color: C.amber },
    { name: '低可靠（<70）', value: tierCounts.low, color: C.red },
  ]
  const total = rows.reduce((s, r) => s + r.value, 0)
  return {
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => `${ttRow(rows[p.dataIndex].color, rows[p.dataIndex].name, `${fmtInt(p.value)} 款（${fmtPct(p.value / total)}）`)}`,
    },
    legend: { orient: 'vertical', right: 4, top: 'middle', itemWidth: 12, itemHeight: 12, textStyle: { color: TEXT_SOFT, fontSize: 14 } },
    series: [
      {
        type: 'pie',
        radius: ['48%', '72%'],
        center: ['36%', '50%'],
        avoidLabelOverlap: true,
        label: {
          show: true,
          position: 'center',
          formatter: () => `{a|${fmtInt(total)}}\n{b|款有评论游戏}`,
          rich: {
            a: { color: '#e7eefb', fontSize: 26, fontWeight: 700, lineHeight: 34 },
            b: { color: TEXT_MUTED, fontSize: 14, lineHeight: 22 },
          },
        },
        emphasis: { label: { show: true } },
        data: rows.map((r) => ({ name: r.name, value: r.value, itemStyle: { color: r.color } })),
      },
    ],
  }
}

/** 可信度评分区间分布柱状图 */
export function trustScoreDistOption(dist) {
  return {
    grid: { left: 10, right: 16, top: 24, bottom: 40, containLabel: true },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const r = dist[params[0].dataIndex]
        return [
          `<div class="tt-title">可信度评分 ${r.label}</div>`,
          ttRow(C.violet, '游戏数', `${fmtInt(r.game_count)} 款`),
          ttRow(C.blue, '占比', fmtPct(r.share)),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: dist.map((d) => d.label),
      axisLabel: { color: TEXT_SOFT, fontSize: 14, rotate: 24, interval: 0 },
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'value',
      name: '游戏数',
      nameLocation: 'middle',
      nameGap: 38,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: (v) => fmtCompact(v) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 38,
        data: dist.map((d) => ({
          value: d.game_count,
          itemStyle: { color: vGradient('rgba(167,139,250,.45)', C.violet), borderRadius: [5, 5, 0, 0] },
          label: { show: true, position: 'top', color: TEXT_SOFT, fontSize: 14, formatter: () => fmtCompact(d.game_count) },
        })),
      },
    ],
  }
}

/** 贝叶斯平滑前后名次变化（上升 / 下滑） */
export function trustShiftOption(risers, fallers) {
  const rows = [...risers.slice(0, 10).map((r) => ({ ...r, dir: 'up' })),
                ...fallers.slice(0, 10).map((r) => ({ ...r, dir: 'down' }))]
    .sort((a, b) => a.rank_shift_bayesian - b.rank_shift_bayesian)
  return {
    grid: { left: 8, right: 52, top: 14, bottom: 44, containLabel: true },
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const r = rows[p.dataIndex]
        return [
          `<div class="tt-title">${esc(displayName(r))}${nameStatusSuffix(r)}</div>`,
          ttRow(C.blue, '评论数', fmtInt(r.review_count)),
          ttRow(C.green, '原始好评率', fmtPct(r.positive_rate)),
          ttRow(C.cyan, '贝叶斯平滑好评率', fmtPct(r.bayesian_positive_rate)),
          ttRow(r.dir === 'up' ? C.green : C.red, '名次变化', `${r.rank_shift_bayesian > 0 ? '+' : ''}${r.rank_shift_bayesian} 位`),
          `<div class="tt-hint">原始第 ${r.rank_raw} 名 → 平滑后第 ${r.rank_bayesian} 名</div>`,
        ].join('')
      },
    },
    xAxis: {
      type: 'value',
      name: '名次上升（右）/ 下滑（左）',
      nameLocation: 'middle',
      nameGap: 30,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: (v) => (v > 0 ? `+${v}` : `${v}`) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    yAxis: {
      type: 'category',
      data: rows.map((r) => displayName(r)),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: TEXT_SOFT, fontSize: 14, width: 210, overflow: 'truncate' },
    },
    series: [
      {
        type: 'bar',
        barWidth: 11,
        data: rows.map((r) => ({
          value: r.rank_shift_bayesian,
          itemStyle: {
            color: r.dir === 'up' ? C.green : C.red,
            borderRadius: r.dir === 'up' ? [0, 4, 4, 0] : [4, 0, 0, 4],
          },
          label: {
            show: true,
            position: r.dir === 'up' ? 'right' : 'left',
            color: r.dir === 'up' ? '#86efac' : '#fda4af',
            fontSize: 14,
            formatter: () => (r.rank_shift_bayesian > 0 ? `+${r.rank_shift_bayesian}` : `${r.rank_shift_bayesian}`),
          },
        })),
      },
    ],
  }
}

// ================================================================== 玩家评价分歧指数
/** 四个累计游玩时长群体的总体好评率 */
export function divergenceGroupOption(groups) {
  return {
    grid: { left: 10, right: 18, top: 30, bottom: 42, containLabel: true },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const g = groups[params[0].dataIndex]
        return [
          `<div class="tt-title">累计游玩 ${esc(g.label)}</div>`,
          ttRow(C.green, '好评率', fmtPct(g.positive_rate)),
          ttRow(C.blue, '评论数', fmtInt(g.review_count)),
          ttRow(C.pink, '好评 / 差评', `${fmtInt(g.positive_count)} / ${fmtInt(g.negative_count)}`),
          ttRow(C.violet, '占匹配评论', fmtPct(g.share_of_matched)),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: groups.map((g) => g.label),
      axisLabel: { color: TEXT_SOFT, fontSize: 14, interval: 0 },
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      name: '好评率',
      nameLocation: 'middle',
      nameGap: 38,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: '{value}%' },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 48,
        data: groups.map((g, i) => ({
          value: Number((g.positive_rate * 100).toFixed(2)),
          itemStyle: {
            color: vGradient(['rgba(251,113,133,.35)', 'rgba(251,191,36,.4)', 'rgba(52,211,153,.4)', 'rgba(77,181,255,.45)'][i],
                             [C.red, C.amber, C.green, C.blue][i]),
            borderRadius: [5, 5, 0, 0],
          },
          label: {
            show: true,
            position: 'top',
            color: TEXT_SOFT,
            fontSize: 14,
            fontWeight: 600,
            formatter: () => `${fmtPct(g.positive_rate)}\n${fmtInt(g.review_count)} 条`,
          },
        })),
      },
    ],
  }
}

/** 分歧指数分布环形图 */
export function divergenceDistOption(dist) {
  const colors = [C.green, '#6ee7b7', C.amber, '#fb923c', C.red, '#e11d48']
  const total = dist.reduce((s, d) => s + d.game_count, 0)
  return {
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const d = dist[p.dataIndex]
        return `${ttRow(colors[p.dataIndex], `D = ${d.label}`, `${fmtInt(d.game_count)} 款（${fmtPct(d.share)}）`)}`
      },
    },
    legend: { orient: 'vertical', right: 4, top: 'middle', itemWidth: 12, itemHeight: 12, textStyle: { color: TEXT_SOFT, fontSize: 14 } },
    series: [
      {
        type: 'pie',
        radius: ['48%', '72%'],
        center: ['35%', '50%'],
        label: {
          show: true,
          position: 'center',
          formatter: () => `{a|${fmtInt(total)}}\n{b|款可计算游戏}`,
          rich: {
            a: { color: '#e7eefb', fontSize: 26, fontWeight: 700, lineHeight: 34 },
            b: { color: TEXT_MUTED, fontSize: 14, lineHeight: 22 },
          },
        },
        data: dist.map((d, i) => ({ name: `D = ${d.label}`, value: d.game_count, itemStyle: { color: colors[i] } })),
      },
    ],
  }
}

/** 分歧指数 TOP N 横向条形图 */
export function divergenceTopOption(rows) {
  const sorted = rows.slice().reverse()
  return {
    grid: { left: 8, right: 58, top: 14, bottom: 42, containLabel: true },
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const r = sorted[p.dataIndex]
        const lines = ['0-1h', '1-10h', '10-100h', '100h+'].map((lab, i) =>
          `${lab}：${fmtInt(r.group_review_counts[i])} 条 · ${r.group_positive_rates[i] == null ? '—' : fmtPct(r.group_positive_rates[i])}`)
        return [
          `<div class="tt-title">${esc(displayName(r))}${nameStatusSuffix(r)}</div>`,
          ttRow(C.red, '分歧指数 D', fmtNum(r.divergence_index, 4)),
          ttRow(C.amber, '最大群体差', fmtPct(r.max_group_gap)),
          ttRow(C.blue, '匹配评论', fmtInt(r.matched_review_count)),
          `<div class="tt-hint">${lines.join('<br/>')}</div>`,
        ].join('')
      },
    },
    xAxis: {
      type: 'value',
      min: 0,
      max: 0.45,
      name: '分歧指数 D（群体好评率标准差）',
      nameLocation: 'middle',
      nameGap: 30,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: (v) => v.toFixed(2) },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    yAxis: {
      type: 'category',
      data: sorted.map((r) => displayName(r)),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: TEXT_SOFT, fontSize: 14, width: 220, overflow: 'truncate' },
    },
    series: [
      {
        type: 'bar',
        barWidth: 13,
        data: sorted.map((r) => ({
          value: r.divergence_index,
          itemStyle: { color: hGradient('rgba(251,113,133,.35)', C.red), borderRadius: [0, 5, 5, 0] },
          label: { show: true, position: 'right', color: '#fda4af', fontSize: 14, fontWeight: 600,
                   formatter: () => fmtNum(r.divergence_index, 3) },
        })),
      },
    ],
  }
}

/** 重度玩家 - 轻度玩家好评率差值（双向条形图） */
export function divergenceGapOption(vetHigher, vetLower) {
  const rows = [...vetHigher.slice(0, 20), ...vetLower.slice(0, 20)]
    .sort((a, b) => a.heavy_minus_light - b.heavy_minus_light)
  if (!vetHigher.length) rows.reverse()
  return {
    grid: { left: 8, right: 60, top: 14, bottom: 44, containLabel: true },
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const r = rows[p.dataIndex]
        return [
          `<div class="tt-title">${esc(displayName(r))}${nameStatusSuffix(r)}</div>`,
          ttRow(r.heavy_minus_light >= 0 ? C.green : C.red, '重度 − 轻度好评率',
                `${r.heavy_minus_light >= 0 ? '+' : ''}${fmtPct(r.heavy_minus_light)}`),
          ttRow(C.pink, '0-1h 好评率', fmtPct(r.group_positive_rates[0])),
          ttRow(C.blue, '100h+ 好评率', fmtPct(r.group_positive_rates[3])),
          ttRow(C.violet, '分歧指数 D', fmtNum(r.divergence_index, 4)),
          ttRow(C.amber, '匹配评论', fmtInt(r.matched_review_count)),
        ].join('')
      },
    },
    xAxis: {
      type: 'value',
      min: -0.25,
      max: 1.0,
      name: '重度玩家更挑剔（左） / 重度玩家更认可（右）',
      nameLocation: 'middle',
      nameGap: 30,
      nameTextStyle: { color: '#8a9db9', fontSize: 14 },
      axisLabel: { ...axisLabel, formatter: (v) => `${(v * 100).toFixed(0)}%` },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    yAxis: {
      type: 'category',
      data: rows.map((r) => displayName(r)),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: TEXT_SOFT, fontSize: 14, width: 210, overflow: 'truncate' },
    },
    series: [
      {
        type: 'bar',
        barWidth: 12,
        data: rows.map((r) => {
          const v = r.heavy_minus_light
          return {
            value: v,
            itemStyle: { color: v >= 0 ? C.green : C.red, borderRadius: v >= 0 ? [0, 4, 4, 0] : [4, 0, 0, 4] },
            label: {
              show: true,
              position: v >= 0 ? 'right' : 'left',
              color: v >= 0 ? '#86efac' : '#fda4af',
              fontSize: 14,
              formatter: () => `${v >= 0 ? '+' : ''}${(v * 100).toFixed(1)}%`,
            },
          }
        }),
      },
    ],
  }
}

/** 单个游戏四群体评价画像（点击表格行切换） */
export function divergenceProfileOption(row) {
  const labels = ['0-1h 轻度', '1-10h 普通', '10-100h 深度', '100h+ 重度']
  return {
    grid: { left: 10, right: 18, top: 26, bottom: 42, containLabel: true },
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (params) => {
        const i = params[0].dataIndex
        const rate = row.group_positive_rates[i]
        return [
          `<div class="tt-title">${esc(labels[i])}</div>`,
          ttRow(C.blue, '评论数', `${fmtInt(row.group_review_counts[i])} 条`),
          ttRow(C.green, '好评率', rate == null ? '无有效数据' : fmtPct(rate)),
        ].join('')
      },
    },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: { color: TEXT_SOFT, fontSize: 14, interval: 0 },
      axisLine: { lineStyle: { color: AXIS_LINE } },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      axisLabel: { ...axisLabel, formatter: '{value}%' },
      splitLine: { lineStyle: { color: SPLIT_LINE } },
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 46,
        data: row.group_positive_rates.map((rate, i) => ({
          value: rate == null ? 0 : Number((rate * 100).toFixed(2)),
          itemStyle: {
            color: rate == null ? 'rgba(138,157,185,.25)' : vGradient('rgba(77,181,255,.4)', C.blue),
            borderRadius: [5, 5, 0, 0],
          },
          label: {
            show: true,
            position: 'top',
            color: TEXT_SOFT,
            fontSize: 14,
            formatter: () => (rate == null ? `无数据(${row.group_review_counts[i]}条)` : `${fmtPct(rate)}\n${row.group_review_counts[i]}条`),
          },
        })),
      },
    ],
  }
}
