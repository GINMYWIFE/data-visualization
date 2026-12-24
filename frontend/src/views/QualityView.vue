<script setup>
import { computed } from 'vue'
import { loadJson, useAsyncData } from '../lib/api'
import { fmtBytes, fmtInt, fmtPct } from '../lib/format'
import { coverageOption, qualityFunnelOption } from '../charts/options'
import ChartCard from '../components/ChartCard.vue'
import EChart from '../components/EChart.vue'
import KpiCard from '../components/KpiCard.vue'
import Callout from '../components/Callout.vue'

const { data, loading, error } = useAsyncData(async () => {
  const [dq, overview] = await Promise.all([loadJson('data_quality.json'), loadJson('overview.json')])
  return { dq, overview }
})

const dq = computed(() => data.value?.dq)
const ov = computed(() => data.value?.overview)
const j = computed(() => dq.value?.joining)
const cl = computed(() => dq.value?.cleaning)

const funnelOpt = computed(() => (dq.value ? qualityFunnelOption(dq.value, ov.value) : null))
const coverageOpt = computed(() => (dq.value ? coverageOption(dq.value) : null))

const outputPass = computed(() => {
  const outs = dq.value?.outputs || []
  return outs.filter((o) => o.parse_ok && !o.contains_nan_literal).length
})

const cleaningRows = computed(() => {
  if (!dq.value) return []
  const c = cl.value
  const r = c.reviews
  const ui = c.user_items
  const b = c.bundles
  const bi = c.bundle_items
  const missingYear = ov.value?.time?.missing_year_reviews ?? 0
  const dated = ov.value?.time?.dated_reviews ?? 0
  const emptyBundleIds = bi.item_id_status?.empty ?? 0
  const multiIds = bi.item_id_status?.multi ?? 0
  return [
    {
      name: '游戏评论',
      raw: r.raw_records,
      final: r.final_records,
      change: `-${fmtInt(r.dropped_duplicates)} 重复`,
      changeTone: 'down',
      note: `按 (user_id, item_id, posted, 正文) 签名去重 ${fmtInt(r.dropped_duplicates)} 条；清洗后空正文 ${fmtInt(r.empty_text_after_clean)} 条保留但不参与文本分析；无效 ID ${fmtInt(r.dropped_invalid_key)} 条`,
    },
    {
      name: '用户-游戏交互',
      raw: ui.raw_records,
      final: ui.final_records,
      change: `-${fmtInt(ui.duplicate_rows_absorbed)} 合并`,
      changeTone: 'down',
      note: `合并 ${fmtInt(ui.duplicate_user_records)} 位重复用户的记录及重复 (user_id, item_id) 对，同一对取最大 playtime_forever / playtime_2weeks；负时长 / 越界异常 ${fmtInt(ui.negative_or_invalid_rows)} 条`,
    },
    {
      name: '捆绑包',
      raw: b.raw_records,
      final: b.final_records,
      change: '0',
      changeTone: 'flat',
      note: `无重复 bundle_id、无无效键；价格缺失 ${fmtInt(b.price_missing)} 个、折扣缺失 ${fmtInt(b.discount_missing)} 个`,
    },
    {
      name: '包内游戏关联',
      raw: bi.raw_records,
      final: bi.final_records,
      change: `+${fmtInt(bi.expanded_rows - bi.raw_records)} 展开 · -${fmtInt(bi.dropped_duplicates)} 去重`,
      changeTone: 'up',
      note: `空 item_id ${fmtInt(emptyBundleIds)} 条无法关联未计入；${fmtInt(multiIds)} 条多 ID 组合条目（如 '217810,217811'）拆分为独立游戏关联；重复 (bundle_id, item_id) 去重 ${fmtInt(bi.dropped_duplicates)} 条`,
    },
    {
      name: '评论时间字段',
      raw: r.final_records,
      final: dated,
      change: `-${fmtInt(missingYear)} 缺年份`,
      changeTone: 'down',
      note: 'Steam 对抓取当年的评论省略年份（如 Posted March 27.），无法可靠还原年份；未做任何填充或推断，不参与时间趋势统计',
    },
  ]
})

const FIELD_LABELS = {
  game_name: 'game_name · 游戏名称',
  genre: 'genre · 游戏类型',
  game_standalone_price: 'price · 游戏独立售价',
  release_date: 'release_date · 游戏发行日期',
  playtime_at_review_time: '评论发布时游玩时长',
  nlp_sentiment_model: 'NLP 情感分类模型',
}

const fieldRows = computed(() => {
  const f = dq.value?.field_coverage_and_limitations
  if (!f) return []
  return Object.entries(f).map(([key, val]) => {
    let extra = ''
    if (key === 'game_name' && val.coverage != null) extra = `评论覆盖率 ${fmtPct(val.coverage)}。`
    if (key === 'genre') {
      extra = `评论覆盖 ${fmtPct(val.coverage_of_reviews)}，游戏覆盖 ${fmtPct(val.coverage_of_games)}。`
    }
    return {
      key,
      label: FIELD_LABELS[key] || key,
      available: val.available,
      note: `${extra}${val.note || ''}`,
    }
  })
})

function statusInfo(v) {
  if (v === true) return { label: '可用', cls: 'pill-pos' }
  if (v === 'partial') return { label: '部分可用', cls: 'pill-amber' }
  return { label: '不可用', cls: 'pill-neg' }
}
</script>

<template>
  <div class="view">
    <div v-if="error" class="state-box">
      <strong>数据质量报告加载失败</strong>
      <span>{{ error.message }}</span>
    </div>

    <div v-else-if="loading" class="skeleton-grid">
      <div v-for="i in 5" :key="i" class="skeleton skeleton-kpi" style="grid-column: span 2"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 6"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 6"></div>
    </div>

    <template v-else-if="dq && j">
      <div class="kpi-grid kpi-grid-5">
        <KpiCard
          accent="blue"
          label="评论 ↔ 交互记录匹配率"
          :value="fmtPct(j.review_user_item_match_rate)"
          :sub="`${fmtInt(j.review_user_item_matched)} / ${fmtInt(j.reviews_total)} 条评论可按 (user_id, item_id) 关联`"
        />
        <KpiCard
          accent="green"
          label="评论游戏名称覆盖"
          :value="fmtPct(j.reviews_name_coverage)"
          :sub="`${fmtInt(j.reviews_name_known)} / ${fmtInt(j.reviews_total)} 条评论；缺名游戏另做语料共识推断`"
        />
        <KpiCard
          accent="violet"
          label="评论游戏类型覆盖"
          :value="fmtPct(j.reviews_genre_coverage)"
          :sub="`${fmtInt(j.reviews_genre_known)} / ${fmtInt(j.reviews_total)} 条评论（仅捆绑包内游戏）`"
        />
        <KpiCard
          accent="amber"
          label="评论所属捆绑包覆盖"
          :value="fmtPct(j.reviews_in_bundle_rate)"
          :sub="`${fmtInt(j.reviews_in_bundle)} / ${fmtInt(j.reviews_total)} 条评论对应游戏出现在 bundle_data.json`"
        />
        <KpiCard
          accent="cyan"
          label="输出文件校验"
          :value="`${outputPass} / ${dq.outputs.length}`"
          unit="通过"
          :sub="`全部可解析且无 NaN/Infinity 字面量 · ${fmtInt(dq.validation.page_files_count)} 个评论分页文件通过`"
        />
      </div>

      <div class="grid">
        <ChartCard
          class="col-6"
          title="评论数据处理漏斗"
          subtitle="从原始评论到可关联交互记录的逐级留存；宽度按记录数等比绘制"
        >
          <EChart :option="funnelOpt" height="400px" aria-label="评论数据处理漏斗图" />
          <p class="tiny-note">
            漏斗仅用于展示留存关系：去重 874 条、空正文 687 条保留但不参与文本分析、缺年份 9,933 条不参与时间统计；
            未剔除任何“有效但字段缺失”的数据，仅按统计口径分流失。
          </p>
        </ChartCard>

        <ChartCard
          class="col-6"
          title="跨文件关联覆盖率"
          subtitle="基于真实关联键 user_id、item_id 统计；分母为对应环节的总体"
        >
          <EChart :option="coverageOpt" height="400px" aria-label="跨文件关联覆盖率条形图" />
          <p class="tiny-note">
            匹配率低不等于数据错误：约 1.67 万位用户为空游戏库（无交互记录），部分评论用户未出现在交互文件快照中；
            类型与捆绑包字段本身仅存于捆绑包数据。
          </p>
        </ChartCard>

        <ChartCard
          class="col-12"
          title="清洗前后记录数对照"
          subtitle="每一步清洗均记录处理前后数量并校验记录数守恒；原始文件只读，不覆盖 data/raw"
        >
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>数据对象</th>
                  <th class="num">原始记录</th>
                  <th class="num">清洗后记录</th>
                  <th class="num">变化</th>
                  <th>处理说明</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in cleaningRows" :key="row.name">
                  <td style="font-weight: 600; color: #e8f1fd">{{ row.name }}</td>
                  <td class="num">{{ fmtInt(row.raw) }}</td>
                  <td class="num">{{ fmtInt(row.final) }}</td>
                  <td class="num">
                    <span class="pill" :class="row.changeTone === 'down' ? 'pill-amber' : row.changeTone === 'up' ? 'pill-blue' : 'pill-muted'">
                      {{ row.change }}
                    </span>
                  </td>
                  <td style="white-space: normal; min-width: 340px; line-height: 1.6">{{ row.note }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="tiny-note">
            说明：包内游戏关联原始 3,525 条中空 item_id 10 条无法关联；展开后 3,542 条、去重 1 条得到 3,541 条有效 (bundle, game) 关联，
            涉及 2,819 款游戏与 613 个至少含 1 条有效关联的捆绑包。
          </p>
        </ChartCard>

        <ChartCard
          class="col-12"
          title="字段可用性与口径限制"
          subtitle="UCSD Steam Version 1 实际存在的字段与缺失字段；缺失字段不臆造、不使用第三方数据补齐"
        >
          <div class="field-grid">
            <div v-for="row in fieldRows" :key="row.key" class="field-card">
              <div class="field-head">
                <span class="field-name">{{ row.label }}</span>
                <span class="pill" :class="statusInfo(row.available).cls">{{ statusInfo(row.available).label }}</span>
              </div>
              <div class="field-note">{{ row.note }}</div>
            </div>
          </div>
        </ChartCard>

        <ChartCard
          v-if="dq.name_inference"
          class="col-12"
          title="缺失游戏名称的语料共识推断"
          :subtitle="`仅使用 Version 1 评论语料：${fmtInt(dq.name_inference.inferred_games)} 款高频缺名游戏获得推断名称，覆盖 ${fmtInt(dq.name_inference.inferred_review_rows)} 条原本无名评论；不覆盖官方 game_name`"
        >
          <div class="mini-stats" style="margin-top: 0; margin-bottom: 12px">
            <span class="mini-stat">官方缺名游戏 <b>{{ fmtInt(dq.name_inference.unnamed_games) }} 款</b></span>
            <span class="mini-stat">成功推断 <b>{{ fmtInt(dq.name_inference.inferred_games) }} 款</b></span>
            <span class="mini-stat">扫描词组 <b>{{ fmtInt(dq.name_inference.distinct_ngrams_scanned) }} 个</b></span>
            <span class="mini-stat">最低游戏内提及 <b>{{ dq.name_inference.thresholds.min_item_df }} 次</b></span>
            <span class="mini-stat">最低专属性 <b>{{ fmtPct(dq.name_inference.thresholds.min_purity) }}</b></span>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>App ID</th>
                  <th>语料推断名称</th>
                  <th class="num">该游戏提及评论</th>
                  <th class="num">全语料提及评论</th>
                  <th class="num">专属性</th>
                  <th class="num">占该游戏评论</th>
                  <th>核实</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="e in dq.name_inference.top_examples" :key="e.item_id">
                  <td class="mono">{{ e.item_id }}</td>
                  <td>
                    <span class="game-label">
                      <span class="game-label-name" style="font-weight: 600; color: #e8f1fd">{{ e.inferred_name }}</span>
                      <span class="name-tag name-tag-inferred">语料推断</span>
                    </span>
                  </td>
                  <td class="num">{{ fmtInt(e.inferred_name_mentions) }}</td>
                  <td class="num">{{ fmtInt(e.inferred_name_corpus_mentions) }}</td>
                  <td class="num">{{ fmtPct(e.inferred_name_purity) }}</td>
                  <td class="num">{{ fmtPct(e.inferred_name_review_share) }}</td>
                  <td>
                    <a class="store-link" :href="`https://store.steampowered.com/app/${e.item_id}/`" target="_blank" rel="noopener noreferrer">Steam 商店 ↗</a>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="tiny-note" style="margin-bottom: 0">
            方法：对本数据集 57,755 条有效文本评论提取 1~4 元词组并统计文档频次，仅对官方 <span class="mono">item_name</span> 为空的游戏，
            按“游戏内提及数 × 专属性（游戏内提及 / 全语料提及）”排序并恢复原始大小写；证据不足的 {{ fmtInt(dq.name_inference.unnamed_games - dq.name_inference.inferred_games) }} 款仍显示 App ID，
            点击行内链接可按数据集 <span class="mono">item_url</span> 规则跳转 Steam 商店核实。<b>推断名称仅作展示，不写入官方字段、不引入外部名称表。</b>
          </p>
        </ChartCard>

        <ChartCard
          class="col-5"
          title="清洗与关联规则"
          subtitle="全部规则在 Python 流水线中显式实现并记录日志"
        >
          <ol class="rule-list">
            <li v-for="(rule, idx) in cl.rules" :key="idx">
              <span class="rule-index">{{ String(idx + 1).padStart(2, '0') }}</span>
              <span>{{ rule }}</span>
            </li>
          </ol>
        </ChartCard>

        <ChartCard
          class="col-7"
          title="抽样与输出文件校验"
          subtitle="前端输出位于 data/output，所有 JSON 使用 UTF-8 编码、英文 snake_case 字段"
        >
          <div class="mini-stats" style="margin-top: 0; margin-bottom: 12px">
            <span class="mini-stat">抽样总量 <b>{{ fmtInt(dq.sampling.sample_reviews) }} 条</b></span>
            <span class="mini-stat">分页文件 <b>{{ fmtInt(dq.sampling.total_pages) }} 个 × {{ dq.sampling.page_size }} 条</b></span>
            <span class="mini-stat">覆盖游戏 <b>{{ fmtInt(dq.sampling.sampled_unique_games) }} 款</b></span>
            <span class="mini-stat">随机种子 <b>{{ dq.sampling.random_seed }}</b></span>
            <span class="mini-stat">分页校验 <b>{{ dq.validation.page_files_count }} 个通过</b></span>
          </div>
          <p class="tiny-note" style="margin-top: 0; margin-bottom: 10px">{{ dq.sampling.note }}</p>
          <div class="table-wrap" style="max-height: 300px">
            <table class="data-table">
              <thead>
                <tr>
                  <th>输出文件</th>
                  <th class="num">大小</th>
                  <th>JSON 解析</th>
                  <th>NaN 字面量</th>
                  <th class="num">顶层键数</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="o in dq.outputs" :key="o.file">
                  <td class="mono" style="color: #d6e4f8">{{ o.file }}</td>
                  <td class="num">{{ fmtBytes(o.bytes) }}</td>
                  <td><span class="pill" :class="o.parse_ok ? 'pill-pos' : 'pill-neg'">{{ o.parse_ok ? '通过' : '失败' }}</span></td>
                  <td><span class="pill" :class="!o.contains_nan_literal ? 'pill-pos' : 'pill-neg'">{{ o.contains_nan_literal ? '含 NaN' : '无' }}</span></td>
                  <td class="num">{{ o.top_level_keys?.length ?? '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <Callout tone="info" style="margin-top: 12px">
            <strong>自审计说明：</strong>{{ dq.self_audit.note }}；评论明细分页（reviews_pages）逐页校验，合计
            {{ fmtInt(dq.sampling.sample_reviews) }} 条且第 1 页与 game_reviews.json 内联数据一致。
          </Callout>
        </ChartCard>

        <div class="col-12">
          <div class="env-strip">
            <div class="env-item">
              <div class="env-label">数据集</div>
              <div class="env-value">
                {{ dq.meta.dataset }}<br />
                <span class="mono">{{ dq.meta.source_url }}</span>
              </div>
            </div>
            <div class="env-item">
              <div class="env-label">原始文件</div>
              <div class="env-value">
                <div v-for="f in dq.meta.raw_files" :key="f.name">
                  {{ f.name }} · {{ fmtBytes(f.bytes) }}
                </div>
              </div>
            </div>
            <div class="env-item">
              <div class="env-label">分析环境</div>
              <div class="env-value">
                Python {{ dq.meta.environment.python }}<br />
                pandas {{ dq.meta.environment.pandas }} · numpy {{ dq.meta.environment.numpy }}
              </div>
            </div>
            <div class="env-item">
              <div class="env-label">生成与验收</div>
              <div class="env-value">
                流水线生成于 {{ dq.meta.generated_at }}<br />
                全部 JSON 解析：{{ dq.validation.all_json_parse_ok ? '通过' : '失败' }} · 无 NaN 字面量：{{ dq.validation.no_nan_literal ? '通过' : '失败' }}
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>
