<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { Search, SlidersHorizontal, Star } from 'lucide-vue-next'
import { getFavorites, type FavoriteSort } from '@/api/favorites'
import { useFavoriteAction } from '@/composables/useFavoriteAction'
import type { ResultItem, ResultStatusFilter } from '@/types/result.d.ts'
import ResultsGrid from '@/components/results/ResultsGrid.vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'

const { t } = useI18n()
const { pendingFavorites, toggleFavorite } = useFavoriteAction()
const defaults = { keyword: '', task: '', status: 'all' as ResultStatusFilter, sort: 'recent' as FavoriteSort }
const filters = reactive({ ...defaults })
const statuses: ResultStatusFilter[] = ['all', 'recommended', 'not_recommended', 'failed', 'pending', 'skipped']
const sorts: { value: FavoriteSort; label: string }[] = [
  { value: 'recent', label: 'recent' },
  { value: 'price_asc', label: 'priceAsc' },
  { value: 'price_desc', label: 'priceDesc' },
]
const items = ref<ResultItem[]>([])
const fileOptions = ref<{ value: string; label: string }[]>([])
const total = ref(0)
const page = ref(1)
const pages = computed(() => Math.max(1, Math.ceil(total.value / 24)))
const isLoading = ref(true)
const showMobileFilters = ref(false)
const error = ref('')
const filtered = computed(() => Boolean(filters.keyword.trim() || filters.task || filters.status !== 'all'))
let request = 0

async function load() {
  const current = ++request
  isLoading.value = true
  error.value = ''
  try {
    const response = await getFavorites({
      keyword: filters.keyword.trim(),
      filename: filters.task || undefined,
      result_status: filters.status,
      sort: filters.sort,
      page: page.value,
    })
    if (current !== request) return
    fileOptions.value = response.file_options
    if (filters.task && !fileOptions.value.some((option) => option.value === filters.task)) {
      filters.task = ''
      return
    }
    total.value = response.total_items
    if (page.value > pages.value) {
      page.value = pages.value
      return
    }
    items.value = response.items
  } catch (e) {
    if (current === request) error.value = (e as Error).message
  } finally {
    if (current === request) isLoading.value = false
  }
}

watch(filters, (_value, _old, cleanup) => {
  ++request
  isLoading.value = true
  const timer = setTimeout(() => {
    if (page.value === 1) void load()
    else page.value = 1
  }, 200)
  cleanup(() => clearTimeout(timer))
})
watch(page, load, { immediate: true })

async function handleRemove(item: ResultItem) {
  if (await toggleFavorite(item, item._favorite_source ?? '') === false) await load()
}
</script>

<template>
  <div>
    <h1 class="mb-3 text-xl font-bold text-gray-800 md:mb-6 md:text-2xl">{{ t('favorites.title') }}</h1>
    <div class="app-surface mb-4 grid grid-cols-2 items-end gap-3 p-3 sm:mb-6 sm:grid-cols-2 sm:p-5 xl:grid-cols-[minmax(0,2fr)_repeat(3,minmax(0,1fr))]">
      <div class="col-span-2 min-w-0 space-y-2 sm:col-span-1">
        <label for="favorite-keyword" class="text-xs font-semibold text-slate-500">{{ t('favorites.keyword') }}</label>
        <div class="relative">
          <Search aria-hidden="true" class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <Input id="favorite-keyword" v-model="filters.keyword" class="pl-9 text-base sm:text-sm" type="search" maxlength="120" :placeholder="t('favorites.placeholder')" />
        </div>
      </div>
      <Button variant="ghost" size="sm" class="col-span-2 h-9 justify-self-start gap-1.5 px-2 sm:hidden"
        :aria-expanded="showMobileFilters" aria-controls="favorite-task favorite-status favorite-order"
        @click="showMobileFilters = !showMobileFilters">
        <SlidersHorizontal class="h-4 w-4" aria-hidden="true" />{{ t('mobileNav.filters') }}
      </Button>
      <div class="min-w-0 space-y-2" :class="{ 'hidden sm:block': !showMobileFilters }">
        <label for="favorite-task" class="text-xs font-semibold text-slate-500">{{ t('favorites.task') }}</label>
        <Select :model-value="filters.task || 'all'" @update:model-value="(value) => filters.task = !value || value === 'all' ? '' : String(value)">
          <SelectTrigger id="favorite-task" class="w-full"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{{ t('favorites.allTasks') }}</SelectItem>
            <SelectItem v-for="option in fileOptions" :key="option.value" :value="option.value">{{ option.label }}</SelectItem>
          </SelectContent>
        </Select>
      </div>
      <div class="min-w-0 space-y-2" :class="{ 'hidden sm:block': !showMobileFilters }">
        <label for="favorite-status" class="text-xs font-semibold text-slate-500">{{ t('results.filters.resultStatus') }}</label>
        <Select v-model="filters.status">
          <SelectTrigger id="favorite-status" class="w-full"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem v-for="status in statuses" :key="status" :value="status">{{ t(`results.filters.statusOptions.${status}`) }}</SelectItem>
          </SelectContent>
        </Select>
      </div>
      <div class="min-w-0 space-y-2" :class="{ 'hidden sm:block': !showMobileFilters }">
        <label for="favorite-order" class="text-xs font-semibold text-slate-500">{{ t('favorites.sort') }}</label>
        <Select v-model="filters.sort">
          <SelectTrigger id="favorite-order" class="w-full"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem v-for="sort in sorts" :key="sort.value" :value="sort.value">{{ t(`favorites.${sort.label}`) }}</SelectItem>
          </SelectContent>
        </Select>
      </div>
    </div>

    <div v-if="error" class="app-alert-error mb-4" role="alert">
      {{ error }}
      <Button variant="outline" size="sm" class="ml-2" @click="load">{{ t('common.refresh') }}</Button>
    </div>
    <template v-else>
      <p class="mb-4 text-sm text-slate-500" role="status">{{ t('favorites.count', { count: total }) }}</p>
      <ResultsGrid :results="items" :is-loading="isLoading" show-favorite :show-block="false"
        :pending-favorites="pendingFavorites" @toggle-favorite="handleRemove">
        <template #empty>
          <Star aria-hidden="true" class="mx-auto mb-3 h-7 w-7 text-slate-300" />
          <p>{{ t(filtered ? 'favorites.noMatches' : 'favorites.empty') }}</p>
          <Button v-if="filtered" class="mt-4" size="sm" variant="outline" @click="Object.assign(filters, defaults)">{{ t('favorites.reset') }}</Button>
          <RouterLink v-else to="/results" class="mt-4 inline-block text-sm font-medium text-primary hover:underline">{{ t('favorites.viewResults') }}</RouterLink>
        </template>
      </ResultsGrid>
      <div v-if="pages > 1" class="mt-6 flex flex-wrap items-center justify-center gap-3">
        <Button size="sm" variant="outline" :disabled="page <= 1 || isLoading" @click="page--">{{ t('favorites.previous') }}</Button>
        <span class="text-sm text-slate-500">{{ t('favorites.page', { page, pages }) }}</span>
        <Button size="sm" variant="outline" :disabled="page >= pages || isLoading" @click="page++">{{ t('favorites.next') }}</Button>
      </div>
    </template>
  </div>
</template>
