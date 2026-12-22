<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { Search } from 'lucide-vue-next'
import { Input } from '@/components/ui/input'
import ResultsGrid from '@/components/results/ResultsGrid.vue'
import { getBuyableCandidates, type CandidateCategory } from '@/api/candidates'
import type { ResultItem } from '@/types/result.d.ts'

const query = ref('')
const category = ref<CandidateCategory>('all')
const items = ref<ResultItem[]>([])
const counts = ref({ buyable: 0, needs_review: 0 })
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const error = ref('')
const pages = computed(() => Math.max(1, Math.ceil(total.value / 24)))
const tabs = computed(() => [
  { value: 'all' as const, label: '全部候选', count: counts.value.buyable + counts.value.needs_review },
  { value: 'buyable' as const, label: '可买候选', count: counts.value.buyable },
  { value: 'needs_review' as const, label: '待核实候选', count: counts.value.needs_review },
])
const explanation = computed(() => category.value === 'buyable'
  ? 'AI 推荐、预算内，且硬条件全部符合。仍需自行验货。'
  : category.value === 'needs_review'
    ? 'AI 推荐且预算内，但缺少部分或全部硬条件证据，需要向卖家核实。'
    : 'AI 推荐且价格在预算内；全部符合的商品优先展示，缺少证据的商品标记待核实。')
let seq = 0
async function load() {
  const current = ++seq
  loading.value = true
  error.value = ''
  try {
    const r = await getBuyableCandidates({ q: query.value.trim(), category: category.value, page: page.value, limit: 24 })
    if (current !== seq) return
    items.value = r.items
    total.value = r.total_items
    counts.value = r.counts
  } catch (e) {
    if (current === seq) { error.value = (e as Error).message; items.value = []; total.value = 0 }
  } finally {
    if (current === seq) loading.value = false
  }
}
watch([query, category, page], ([q, c], previous, onCleanup) => {
  if (previous && (q !== previous[0] || c !== previous[1]) && page.value !== 1) {
    page.value = 1
    return
  }
  ++seq
  loading.value = true
  const timer = setTimeout(load, previous && q !== previous[0] ? 250 : 0)
  onCleanup(() => clearTimeout(timer))
}, { immediate: true })
</script>

<template>
  <div>
    <h1 class="mb-2 text-xl font-bold text-gray-800 md:text-2xl">可买候选</h1>
    <p class="mb-5 text-sm text-slate-500">{{ explanation }}</p>
    <div class="app-surface mb-5 space-y-3 p-3">
      <div class="flex flex-wrap gap-2" aria-label="候选类型">
        <button v-for="tab in tabs" :key="tab.value" type="button"
          :aria-pressed="category === tab.value"
          class="rounded-lg border px-3 py-2 text-sm font-medium transition-colors"
          :class="category === tab.value ? 'border-blue-500 bg-blue-50 text-blue-700' : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'"
          @click="category = tab.value">
          {{ tab.label }} <span class="ml-1 tabular-nums">{{ tab.count }}</span>
        </button>
      </div>
      <div class="relative">
        <Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"/>
        <Input v-model="query" class="pl-9" type="search" placeholder="搜索商品标题、卖家或商品ID"/>
      </div>
    </div>
    <div v-if="error" class="app-alert-error mb-4" role="alert">{{ error }}</div>
    <template v-else>
      <p v-if="!loading" class="mb-3 text-sm text-slate-600">共 {{ total }} 个商品</p>
      <ResultsGrid :results="items" :is-loading="loading" :show-favorite="false" :show-block="false">
        <template #empty>{{ category === 'buyable' ? '暂无满足全部条件的商品，可切换到待核实候选。' : '暂无符合当前筛选条件的商品。' }}</template>
      </ResultsGrid>
      <nav v-if="pages > 1" class="mt-5 flex items-center justify-center gap-4">
        <button class="rounded-lg border px-3 py-2 text-sm disabled:opacity-40" :disabled="page <= 1 || loading" @click="page--">上一页</button>
        <span class="text-sm text-slate-600">{{ page }} / {{ pages }}</span>
        <button class="rounded-lg border px-3 py-2 text-sm disabled:opacity-40" :disabled="page >= pages || loading" @click="page++">下一页</button>
      </nav>
    </template>
  </div>
</template>
