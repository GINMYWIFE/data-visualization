<script setup>
import { computed, ref } from 'vue'
import { loadJson, useAsyncData } from '../lib/api'
import { fmtInt, fmtNum, fmtPct } from '../lib/format'
import { distinctiveOption, wordBarOption, wordCloudOption } from '../charts/options'
import ChartCard from '../components/ChartCard.vue'
import EChart from '../components/EChart.vue'
import KpiCard from '../components/KpiCard.vue'
import Callout from '../components/Callout.vue'
import SegmentedTabs from '../components/SegmentedTabs.vue'

const { data, loading, error } = useAsyncData(async () => {
  const [overview, sentiment, wordcloud] = await Promise.all([
    loadJson('overview.json'),
    loadJson('sentiment.json'),
    loadJson('wordcloud.json'),
  ])
  return { overview, sentiment, wordcloud }
})

const ov = computed(() => data.value?.overview)
const sent = computed(() => data.value?.sentiment)
const wc = computed(() => data.value?.wordcloud)

const cloudMode = ref('all')
const cloudOptions = [
  { label: '全量评论', value: 'all' },
  { label: '正面评论', value: 'pos' },
  { label: '负面评论', value: 'neg' },
]

const cloudWords = computed(() => {
  if (!wc.value) return []
  if (cloudMode.value === 'pos') return wc.value.positive_words
  if (cloudMode.value === 'neg') return wc.value.negative_words
  return wc.value.words
})
const cloudOpt = computed(() => wordCloudOption(cloudWords.value, cloudMode.value))

const posBarOpt = computed(() =>
  sent.value ? wordBarOption(sent.value.top_positive, 'rgba(52, 211, 153, 0.35)', '#34d399', 15) : null,
)
const negBarOpt = computed(() =>
  sent.value ? wordBarOption(sent.value.top_negative, 'rgba(251, 113, 133, 0.35)', '#fb7185', 15) : null,
)
const distinctiveOpt = computed(() => (sent.value ? distinctiveOption(sent.value.comparison) : null))

const compareTab = ref('pos')
const compareOptions = [
  { label: '正面倾向词', value: 'pos' },
  { label: '负面倾向词', value: 'neg' },
]
const compareRows = computed(() => {
  const c = sent.value?.comparison
  if (!c) return []
  return compareTab.value === 'pos' ? c.positive_distinctive.slice(0, 15) : c.negative_distinctive.slice(0, 15)
})

const distinctiveExample = computed(() => {
  const n = sent.value?.comparison?.negative_distinctive?.[0]
  if (!n) return ''
  return `${n.word} 在正面评论中提及 ${fmtInt(n.positive_count)} 次、负面评论中提及 ${fmtInt(n.negative_count)} 次，提及正率仅 ${fmtPct(n.positive_share_in_mentions, 1)}，比整体正率低 ${(Math.abs(n.lift_vs_overall_positive_rate) * 100).toFixed(1)} 个百分点，是强负面信号词。`
})

const posTokenShare = computed(() => {
  const t = sent.value?.totals
  return t && t.total_tokens ? t.positive_tokens / t.total_tokens : null
})
const negTokenShare = computed(() => {
  const t = sent.value?.totals
  return t && t.total_tokens ? t.negative_tokens / t.total_tokens : null
})
</script>

<template>
  <div class="view">
    <div v-if="error" class="state-box">
      <strong>文本分析数据加载失败</strong>
      <span>{{ error.message }}</span>
    </div>

    <div v-else-if="loading" class="skeleton-grid">
      <div v-for="i in 5" :key="i" class="skeleton skeleton-kpi" style="grid-column: span 2"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 12; height: 420px"></div>
    </div>

    <template v-else-if="sent && wc">
      <div class="kpi-grid kpi-grid-5">
        <KpiCard
          accent="blue"
          label="有正文评论"
          :value="fmtInt(ov.review_text.reviews_with_text)"
          unit="条"
          :sub="`占清洗后评论 ${fmtPct(ov.review_text.text_coverage_rate)}（其余仅评分无文本）`"
        />
        <KpiCard
          accent="cyan"
          label="平均评论长度"
          :value="fmtNum(ov.review_text.avg_review_length_chars, 1)"
          unit="字符"
          :sub="`中位数 ${fmtInt(ov.review_text.median_review_length_chars)} 字符 · 平均 ${fmtNum(ov.review_text.avg_review_words, 2)} 词`"
        />
        <KpiCard
          accent="violet"
          label="分词后有效词元"
          :value="fmtInt(sent.totals.total_tokens)"
          unit="个"
          :sub="`唯一词 ${fmtInt(sent.totals.unique_words)} 个 · 停用词 ${fmtInt(sent.meta.stopwords_count)} 个（含领域套话词 ${sent.meta.domain_stopwords.length} 个）`"
        />
        <KpiCard
          accent="green"
          label="正面评论词元"
          :value="fmtInt(sent.totals.positive_tokens)"
          unit="个"
          :sub="`占全部有效词元 ${fmtPct(posTokenShare)} · 含词元评论 ${fmtInt(sent.meta.positive_reviews_with_tokens)} 条`"
        />
        <KpiCard
          accent="red"
          label="负面评论词元"
          :value="fmtInt(sent.totals.negative_tokens)"
          unit="个"
          :sub="`占全部有效词元 ${fmtPct(negTokenShare)} · 含词元评论 ${fmtInt(sent.meta.negative_reviews_with_tokens)} 条`"
        />
      </div>

      <ChartCard
        title="评论文本词云 TOP 100"
        subtitle="英文分词（小写、去 HTML/URL/Steam 表情代码、去停用词）后按词频绘制；字号由词频决定，未做词形还原（单复数视为不同词）"
        :badge="`${cloudWords.length} 个词`"
      >
        <template #extra>
          <SegmentedTabs v-model="cloudMode" :options="cloudOptions" label="词云分组" />
        </template>
        <EChart :key="`cloud-${cloudMode}`" :option="cloudOpt" height="420px" :aria-label="`${cloudMode === 'all' ? '全量' : cloudMode === 'pos' ? '正面' : '负面'}评论词云`" />
        <p class="tiny-note">
          全量词云中每个词的颜色仅用于视觉区分；正面词云与负面词云分别使用各自分组的词频（正面评论按 Steam recommend=True 分组）。
        </p>
      </ChartCard>

      <div class="grid">
        <ChartCard
          class="col-6"
          title="正面评论高频词 TOP 15"
          subtitle="出现在 Steam 推荐（recommend=True）评论中的词频 TOP 15"
          badge="正面"
        >
          <EChart :option="posBarOpt" height="340px" aria-label="正面评论高频词条形图" />
        </ChartCard>

        <ChartCard
          class="col-6"
          title="负面评论高频词 TOP 15"
          subtitle="出现在 Steam 不推荐（recommend=False）评论中的词频 TOP 15"
          badge="负面"
        >
          <EChart :option="negBarOpt" height="340px" aria-label="负面评论高频词条形图" />
        </ChartCard>

        <ChartCard
          class="col-7"
          title="正负面倾向关键词：提及次数对比"
          :subtitle="`双向条形图：向左为负面评论提及次数、向右为正面评论提及次数；入选词按“提及正率 − 整体正率（${fmtPct(sent.comparison.overall_positive_rate)}）”的区分度挑选，绿色偏正面、红色偏负面`"
        >
          <EChart :option="distinctiveOpt" height="492px" aria-label="正面与负面倾向关键词提及次数对比图" />
          <p class="tiny-note">
            各取区分度榜单前 10 个词；下方红色组为负面倾向词、上方绿色组为正面倾向词。{{ distinctiveExample }}
          </p>
        </ChartCard>

        <ChartCard
          class="col-5"
          title="区分度关键词明细"
          :subtitle="`整体好评率 ${fmtPct(sent.comparison.overall_positive_rate)} · 提及量 ≥ ${sent.comparison.min_mentions} 且满足文档频次阈值`"
        >
          <template #extra>
            <SegmentedTabs v-model="compareTab" :options="compareOptions" label="关键词倾向" />
          </template>
          <div class="table-wrap compact" style="max-height: 440px">
            <table class="data-table">
              <thead>
                <tr>
                  <th>关键词</th>
                  <th class="num">正面提及</th>
                  <th class="num">负面提及</th>
                  <th class="num">文档频次</th>
                  <th class="num">正率差</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in compareRows" :key="row.word">
                  <td>
                    <span style="font-weight: 600; color: #e5eefb">{{ row.word }}</span>
                  </td>
                  <td class="num">{{ fmtInt(row.positive_count) }}</td>
                  <td class="num">{{ fmtInt(row.negative_count) }}</td>
                  <td class="num">{{ fmtInt(row.doc_frequency_total) }}</td>
                  <td class="num">
                    <span class="rate" :class="row.lift_vs_overall_positive_rate >= 0 ? 'good' : 'low'">
                      {{ row.lift_vs_overall_positive_rate > 0 ? '+' : '' }}{{ (row.lift_vs_overall_positive_rate * 100).toFixed(1) }} pp
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <Callout tone="info" style="margin-top: 12px">
            <strong>看表提示：</strong>负面高频词中同样会出现 good / fun 等词（如“玩法有趣但优化很差”），
            因此判断口碑不能只看词频，要结合区分度（正率差）。
          </Callout>
        </ChartCard>

        <div class="col-12">
          <Callout tone="warn">
            <strong>情感口径：</strong>全部分析中的“正面 / 负面”均基于 Steam 原始 <b>recommend</b> 标签（True=推荐 / False=不推荐），
            未使用外部 NLP 情感模型，避免把“模型判断的文本情绪”与“玩家是否推荐”混为一谈。分词仅针对英文单词，未做语种识别，
            评论中的西班牙语 / 葡萄牙语词汇（如 excelente、personajes）也会进入词频榜，属于真实语料特征；
            停用词过滤包含标准英文停用词与评论场景领域词（如 game、play、steam 等），完整列表见 <span class="mono">sentiment.json</span>。
          </Callout>
        </div>
      </div>
    </template>
  </div>
</template>
