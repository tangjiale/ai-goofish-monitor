<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { Search } from 'lucide-vue-next'
import { Input } from '@/components/ui/input'
import ResultsGrid from '@/components/results/ResultsGrid.vue'
import { getBuyableCandidates } from '@/api/candidates'
import type { ResultItem } from '@/types/result.d.ts'
const query = ref(''); const items = ref<ResultItem[]>([]); const total = ref(0); const page = ref(1); const loading = ref(false); const error = ref('')
const pages = computed(() => Math.max(1, Math.ceil(total.value / 24)))
let seq = 0
async function load() { const current = ++seq; loading.value = true; error.value = ''; try { const r = await getBuyableCandidates({ q: query.value.trim(), page: page.value, limit: 24 }); if (current !== seq) return; items.value = r.items; total.value = r.total_items } catch (e) { if (current === seq) error.value = (e as Error).message } finally { if (current === seq) loading.value = false } }
watch(query, () => { page.value = 1; const timer = setTimeout(load, 250); return () => clearTimeout(timer) }); watch(page, load, { immediate: true })
</script>
<template><div><h1 class="mb-2 text-xl font-bold text-gray-800 md:text-2xl">可买候选</h1><p class="mb-5 text-sm text-slate-500">仅展示分析成功、硬条件全部符合且价格在预算内的商品</p><div class="app-surface mb-5 p-3"><div class="relative"><Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"/><Input v-model="query" class="pl-9" type="search" placeholder="搜索商品标题、卖家或商品ID"/></div></div><div v-if="error" class="app-alert-error mb-4" role="alert">{{ error }}</div><p v-if="!loading" class="mb-3 text-sm text-slate-600">共 {{ total }} 个可买候选</p><ResultsGrid :results="items" :is-loading="loading" :show-favorite="false" :show-block="false"/><div v-if="!loading && !items.length" class="py-16 text-center text-slate-500">暂无满足全部条件的商品</div><nav v-if="pages > 1" class="mt-5 flex items-center justify-center gap-4"><button class="rounded-lg border px-3 py-2 text-sm disabled:opacity-40" :disabled="page <= 1 || loading" @click="page--">上一页</button><span class="text-sm text-slate-600">{{ page }} / {{ pages }}</span><button class="rounded-lg border px-3 py-2 text-sm disabled:opacity-40" :disabled="page >= pages || loading" @click="page++">下一页</button></nav></div></template>
