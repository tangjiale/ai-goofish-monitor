<script setup lang="ts">
import { ref, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { ResultItem } from '@/types/result.d.ts'
import {
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import Badge from '@/components/ui/badge/Badge.vue'
import { ExternalLink, TrendingUp, TrendingDown, Info, User, Clock, CheckCircle2, XCircle, AlertCircle, EyeOff, Eye, Star } from 'lucide-vue-next'
import HardConditions from './HardConditions.vue'
import { formatDateTime } from '@/i18n'

interface Props {
  item: ResultItem
  showBlock?: boolean
  showFavorite?: boolean
  favoritePending?: boolean
}

const props = defineProps<Props>()
const emit = defineEmits<{
  (e: 'toggle-block', item: ResultItem): void
  (e: 'toggle-favorite', item: ResultItem): void
}>()
const { t } = useI18n()

const info = props.item.商品信息
const seller = props.item.卖家信息
const ai = computed(() => props.item.ai_analysis)
const priceInsight = props.item.price_insight

const resultStatus = computed(() => props.item._result_status ?? 'pending')
const analysisFailed = computed(() => resultStatus.value === 'failed')
const hasPurchaseVerdict = computed(() => ['recommended', 'not_recommended'].includes(resultStatus.value))
const hasAiVerdict = computed(() => hasPurchaseVerdict.value && ai.value?.analysis_source !== 'keyword')
const hasHardBlocker = computed(() => ai.value?.hard_checks?.some((check) => check.status === 'unmet') === true)
const hasPendingChecks = computed(() => props.item._candidate_status === 'needs_review' || ai.value?.hard_checks?.some((check) => check.status === 'unknown') === true)
const failureMessage = computed(() => {
  // Pre-upgrade rows only contain a raw technical string; keep them readable too.
  const raw = [ai.value?.error, ai.value?.reason].filter(Boolean).join(' ').toLowerCase()
  const code = ai.value?.error_code ?? (
    /unterminated string|输出达到 token 上限|推理块未结束/.test(raw) ? 'incomplete'
      : /缺少必需字段|字段类型不正确|expecting property name|expecting value|invalid json/.test(raw) ? 'format'
        : /timed out|timeout/.test(raw) ? 'timeout'
          : /返回空|returned none/.test(raw) ? 'empty' : 'unavailable'
  )
  const labels: Record<string, string> = {
    incomplete: 'incomplete', format: 'format', empty: 'empty',
    timeout: 'timeout', missing_prompt: 'missingPrompt',
  }
  return t(`results.card.failure.${labels[code] ?? 'unavailable'}`)
})
const isRecommended = computed(() => resultStatus.value === 'recommended')
const recommendationStatus = computed(() => {
  if (analysisFailed.value) return { label: t('results.card.analysisFailed'), color: 'bg-amber-500', icon: AlertCircle, text: 'text-amber-600', bg: 'bg-amber-50' }
  if (hasAiVerdict.value && hasHardBlocker.value) return { label: t('hardChecks.hasBlocker'), color: 'bg-rose-500', icon: XCircle, text: 'text-rose-700', bg: 'bg-rose-50' }
  if (isRecommended.value && hasAiVerdict.value && hasPendingChecks.value) return { label: t('hardChecks.needsReview'), color: 'bg-amber-500', icon: AlertCircle, text: 'text-amber-700', bg: 'bg-amber-50' }
  if (isRecommended.value) return { label: t('results.card.strongRecommend'), color: 'bg-emerald-500', icon: CheckCircle2, text: 'text-emerald-600', bg: 'bg-emerald-50' }
  if (resultStatus.value === 'not_recommended') return { label: t('results.card.notRecommended'), color: 'bg-rose-500', icon: XCircle, text: 'text-rose-600', bg: 'bg-rose-50' }
  if (resultStatus.value === 'skipped') return { label: t('results.filters.statusOptions.skipped'), color: 'bg-slate-400', icon: Info, text: 'text-slate-600', bg: 'bg-slate-50' }
  return { label: t('results.filters.statusOptions.pending'), color: 'bg-amber-500', icon: AlertCircle, text: 'text-amber-600', bg: 'bg-amber-50' }
})

const imageUrl = info.商品图片列表?.[0] || info.商品主图链接 || ''
const crawlTime = props.item.爬取时间
  ? formatDateTime(props.item.爬取时间, { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
  : t('common.unknown')
const matchScore = computed(() => typeof ai.value?.value_score === 'number' && Number.isFinite(ai.value.value_score) ? Math.min(100, Math.max(0, ai.value.value_score)) : null)
const isHidden = computed(() => props.item._effective_hidden === true || props.item._status === 'hidden')
const isRuleHidden = computed(() => props.item._hidden_reason === 'rule')
const canToggleBlock = computed(() => props.item._hidden_reason !== 'rule' && props.item._hidden_reason !== 'expired')
const hiddenLabel = computed(() => {
  if (props.item._hidden_reason === 'rule') return t('results.card.blacklisted')
  if (props.item._hidden_reason === 'expired') return t('results.card.expired')
  return t('results.card.hidden')
})

const expanded = ref(false)
const showDetails = ref(false)
</script>

<template>
  <Card class="group flex flex-col h-full border-none shadow-glass hover:shadow-card-hover transition-all duration-300 rounded-2xl overflow-hidden bg-white/80 backdrop-blur-sm" :class="{ 'opacity-50': isHidden }">
    <!-- Image Header -->
    <div class="relative aspect-[4/3] overflow-hidden">
      <div class="absolute inset-0 bg-slate-200 animate-pulse" v-if="!imageUrl"></div>
      <img
        v-else
        :src="imageUrl"
        :alt="info.商品标题"
        class="w-full h-full object-cover transition-transform duration-500 group-hover:scale-110"
        loading="lazy"
      />
      <!-- Hidden overlay -->
      <div v-if="isHidden" class="absolute inset-0 bg-black/30 flex items-center justify-center">
        <span class="text-white/80 text-xs font-semibold uppercase tracking-wider">{{ hiddenLabel }}</span>
      </div>
      <!-- Overlays -->
      <div class="absolute top-3 left-3 flex gap-2">
        <Badge v-if="isRecommended && !isHidden && !hasHardBlocker && !hasPendingChecks" variant="default" class="bg-emerald-500/90 backdrop-blur-md border-none shadow-sm">
          {{ t('results.card.curated') }}
        </Badge>
        <Badge v-if="isRuleHidden" variant="secondary" class="bg-slate-900/75 text-white border-none backdrop-blur-md shadow-sm">
          {{ t('results.card.blacklisted') }}
        </Badge>
      </div>
      <div class="absolute top-3 right-3 flex items-center gap-1.5">
        <button
          v-if="showBlock && canToggleBlock"
          type="button"
          @click="emit('toggle-block', props.item)"
          :aria-label="isHidden ? t('results.card.unblock') : t('results.card.block')"
          class="flex rounded-full bg-white/30 p-1.5 text-white backdrop-blur-md border border-white/40 shadow-sm opacity-100 transition-opacity sm:opacity-0 sm:group-hover:opacity-100 sm:focus-visible:opacity-100 hover:bg-white/50"
        >
          <EyeOff v-if="!isHidden" class="w-4 h-4" />
          <Eye v-else class="w-4 h-4" />
        </button>
         <a
           :href="info.商品链接"
           target="_blank"
           rel="noopener noreferrer"
           :aria-label="t('results.card.detail')"
           class="flex rounded-full bg-white/30 p-1.5 text-white backdrop-blur-md border border-white/40 shadow-sm opacity-100 transition-opacity sm:opacity-0 sm:group-hover:opacity-100 sm:focus-visible:opacity-100"
         >
            <ExternalLink class="w-4 h-4" />
         </a>
        <button
          v-if="showFavorite && info.商品ID"
          type="button"
          :disabled="favoritePending"
          :aria-pressed="item._favorited === true"
          :aria-label="item._favorited ? t('favorites.remove') : t('favorites.add')"
          :title="item._favorited ? t('favorites.remove') : t('favorites.add')"
          class="flex h-11 w-11 shrink-0 sm:h-9 sm:w-9 items-center justify-center rounded-full border border-white/60 bg-white/95 text-slate-600 shadow-sm transition-colors hover:bg-amber-50 hover:text-amber-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600 disabled:opacity-60"
          @click="emit('toggle-favorite', item)"
        >
          <Star class="h-[18px] w-[18px]" :class="{ 'fill-amber-400 text-amber-700': item._favorited }" />
        </button>
      </div>
    </div>

    <CardHeader class="p-4 pb-2">
      <div class="flex justify-between items-start gap-3">
        <CardTitle class="text-base font-semibold text-slate-800 line-clamp-2 leading-snug flex-grow h-10">
          <a :href="info.商品链接" target="_blank" rel="noopener noreferrer" class="hover:text-primary transition-colors">
            {{ info.商品标题 }}
          </a>
        </CardTitle>
      </div>
      <div class="flex items-baseline gap-1 mt-2">
        <span class="text-2xl font-bold text-rose-600 tracking-tight">{{ info.当前售价 }}</span>
        <span v-if="info['商品原价']" class="text-xs text-slate-400 line-through mb-1">{{ info['商品原价'] }}</span>
      </div>
    </CardHeader>

    <CardContent class="p-4 pt-2 flex-grow">
      <HardConditions v-if="hasAiVerdict" :checks="ai?.hard_checks" class="mb-3" />

      <!-- AI Insight Section -->
      <div class="rounded-xl p-3 border border-slate-100" :class="recommendationStatus.bg">
        <div class="flex items-center justify-between mb-2">
          <div class="flex items-center gap-2">
            <component :is="recommendationStatus.icon" class="w-4 h-4" :class="recommendationStatus.text" />
            <span class="text-sm font-bold" :class="recommendationStatus.text">{{ recommendationStatus.label }}</span>
          </div>
          <div v-if="hasAiVerdict && matchScore !== null" class="flex items-center gap-1">
             <span class="text-[10px] font-medium uppercase tracking-wider text-slate-400">{{ t('hardChecks.aiScore') }}</span>
             <span class="text-sm font-black" :class="recommendationStatus.text">{{ matchScore }}/100</span>
          </div>
        </div>
        
        <div v-if="hasAiVerdict && matchScore !== null" class="w-full h-1.5 bg-white/50 rounded-full overflow-hidden mb-3">
          <div 
            class="h-full transition-all duration-1000 ease-out rounded-full" 
            :class="recommendationStatus.color"
            :style="{ width: `${matchScore}%` }"
          ></div>
        </div>

        <p class="text-xs leading-relaxed text-slate-600" :class="{ 'line-clamp-2': !expanded }">
           {{ analysisFailed ? failureMessage : ai?.reason || t('results.filters.statusOptions.pending') }}
        </p>
        
        <button
          type="button"
          v-if="!analysisFailed && ai?.reason && ai.reason.length > 50"
          @click="expanded = !expanded" 
          class="mt-1 text-[10px] font-bold uppercase text-primary/70 hover:text-primary transition-colors flex items-center gap-1"
        >
          {{ expanded ? t('results.card.collapse') : t('results.card.expand') }}
          <Info class="w-3 h-3" />
        </button>
      </div>

      <!-- Price Stats Grid -->
      <div v-if="priceInsight?.observation_count" class="mt-4 grid grid-cols-2 gap-3">
        <div class="bg-slate-50/50 p-2.5 rounded-xl border border-slate-100/50 group/stat">
          <div class="flex items-center gap-1.5 text-[10px] font-medium text-slate-400 mb-1">
            <TrendingUp class="w-3 h-3" /> {{ t('results.card.marketAvg') }}
          </div>
          <div class="text-sm font-bold text-slate-700">
            {{ priceInsight.market_avg_price ? `¥${priceInsight.market_avg_price}` : '—' }}
          </div>
        </div>
        <div class="bg-slate-50/50 p-2.5 rounded-xl border border-slate-100/50">
          <div class="flex items-center gap-1.5 text-[10px] font-medium text-slate-400 mb-1">
            <TrendingDown class="w-3 h-3" /> {{ t('results.card.historicalLow') }}
          </div>
          <div class="text-sm font-bold text-slate-700">
            {{ priceInsight.min_price ? `¥${priceInsight.min_price}` : '—' }}
          </div>
        </div>
      </div>
    </CardContent>

    <CardFooter class="px-4 py-3 bg-slate-50/30 border-t border-slate-100/60 flex items-center justify-between text-[10px]">
      <div class="flex items-center gap-3 text-slate-400">
        <div class="flex items-center gap-1">
          <User class="w-3 h-3" />
          <span class="truncate max-w-[60px]">{{ seller.卖家昵称 || info.卖家昵称 || t('results.card.anonymous') }}</span>
        </div>
        <div class="flex items-center gap-1">
          <Clock class="w-3 h-3" />
          <span>{{ crawlTime }}</span>
        </div>
      </div>
      <div class="flex items-center gap-3"><button type="button" class="font-bold text-slate-600 hover:text-primary" @click="showDetails = true">详情</button><a :href="info.商品链接" target="_blank" rel="noopener noreferrer" class="flex items-center gap-1 text-primary font-bold hover:gap-1.5 transition-all">{{ t('results.card.detail') }} <ExternalLink class="w-3 h-3" /></a></div>
    </CardFooter>
  </Card>
  <div v-if="showDetails" class="fixed inset-0 z-[120] flex items-end justify-center bg-slate-950/40 p-3 sm:items-center" role="dialog" aria-modal="true" @click.self="showDetails = false">
    <section class="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl">
      <div class="mb-4 flex items-start justify-between gap-4"><div><h2 class="text-lg font-bold text-slate-900">{{ info.商品标题 }}</h2><p class="mt-1 text-sm text-slate-500">卖家：{{ seller.卖家昵称 || info.卖家昵称 || '未知' }} · 当前价：{{ info.当前售价 || '未知' }}</p></div><button type="button" class="rounded-lg px-3 py-1 text-slate-500 hover:bg-slate-100" @click="showDetails = false">关闭</button></div>
      <div v-if="info.商品图片列表?.length" class="mb-4 flex gap-2 overflow-x-auto"><img v-for="(image, index) in info.商品图片列表" :key="index" :src="image" class="h-20 w-20 rounded-lg object-cover" alt="商品图片" /></div>
      <div class="mb-4 rounded-xl border border-slate-200 bg-slate-50 p-3"><h3 class="mb-1 font-semibold">卖家原文/商品描述</h3><p class="whitespace-pre-wrap text-sm text-slate-700">{{ info.商品描述 || info.描述 || '暂无卖家描述' }}</p></div>
      <div class="mb-4 rounded-xl border border-blue-100 bg-blue-50/60 p-3"><h3 class="mb-2 font-semibold text-blue-900">AI 分析证据</h3><p class="whitespace-pre-wrap text-sm text-slate-700">{{ ai?.reason || '暂无 AI 分析' }}</p><HardConditions v-if="ai?.hard_checks?.length" :checks="ai.hard_checks" class="mt-3" /></div>
      <div class="rounded-xl border border-amber-100 bg-amber-50/60 p-3 text-sm text-amber-800">平台验货或 AI 分析不能证明商品一定正品，请以平台规则和实物核验为准。</div>
    </section>
  </div>
</template>
