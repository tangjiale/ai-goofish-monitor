<script setup lang="ts">
import { computed, ref } from 'vue'
import { Search, SlidersHorizontal } from 'lucide-vue-next'
import { Input } from '@/components/ui/input'
import { useI18n } from 'vue-i18n'
import type { ResultStatusFilter } from '@/types/result.d.ts'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Checkbox } from '@/components/ui/checkbox'
import { Label } from '@/components/ui/label'
import { Button } from '@/components/ui/button'

interface FileOption {
  value: string
  label: string
  taskName?: string
}

interface Props {
  files: string[]
  fileOptions?: FileOption[]
  selectedFile: string | null
  aiRecommendedOnly: boolean
  keywordRecommendedOnly: boolean
  includeHidden: boolean
  resultStatus: ResultStatusFilter
  sortBy: 'crawl_time' | 'publish_time' | 'price' | 'keyword_hit_count'
  sortOrder: 'asc' | 'desc'
  isLoading: boolean
  isReady: boolean
}

const props = defineProps<Props>()
const { t } = useI18n()
const showAdvanced = ref(false)
const query = ref('')
const minimum = ref<number | string>('')
const maximum = ref<number | string>('')
const searchError = ref('')
const appliedBudget = ref('')


const options = computed(() => {
  if (!props.isReady) {
    return []
  }
  if (props.fileOptions && props.fileOptions.length > 0) {
    return props.fileOptions
  }
  return props.files.map((file) => ({ value: file, label: file }))
})

const selectedLabel = computed(() => {
  if (!props.isReady) return t('results.filters.loadingTaskNames')
  if (options.value.length === 0) return t('results.filters.noResults')
  if (!props.selectedFile) return t('results.filters.chooseResult')
  const match = options.value.find((option) => option.value === props.selectedFile)
  return match ? match.label : t('results.filters.taskNameLabel', { task: t('common.unnamed') })
})

const labelClass = computed(() => {
  const classes = ['transition-opacity', 'duration-200']
  if (!props.isReady || !props.selectedFile || options.value.length === 0) {
    classes.push('text-muted-foreground')
  }
  classes.push(props.isReady ? 'opacity-100' : 'opacity-70')
  return classes.join(' ')
})

const isSelectDisabled = computed(() => !props.isReady || options.value.length === 0)

const emit = defineEmits<{
  (e: 'update:selectedFile', value: string): void
  (e: 'update:aiRecommendedOnly', value: boolean): void
  (e: 'update:keywordRecommendedOnly', value: boolean): void
  (e: 'update:includeHidden', value: boolean): void
  (e: 'update:resultStatus', value: ResultStatusFilter): void
  (e: 'update:sortBy', value: 'crawl_time' | 'publish_time' | 'price' | 'keyword_hit_count'): void
  (e: 'update:sortOrder', value: 'asc' | 'desc'): void
  (e: 'search', value: { q?: string; min_price?: number; max_price?: number }): void
  (e: 'refresh'): void
  (e: 'export'): void
  (e: 'delete'): void
  (e: 'manage-blacklist'): void
}>()

const resultStatuses: ResultStatusFilter[] = ['all', 'recommended', 'not_recommended', 'failed', 'pending', 'skipped']
const allowRecommendedSource = computed(() => ['all', 'recommended'].includes(props.resultStatus))

function applySearch() {
  const min = String(minimum.value).trim() ? Number(minimum.value) : undefined
  const max = String(maximum.value).trim() ? Number(maximum.value) : undefined
  if ([min, max].some((v) => v !== undefined && (!Number.isFinite(v) || v < 0 || v > 100_000_000))
    || (min !== undefined && max !== undefined && min > max)) {
    searchError.value = t('mobileNav.invalidBudget')
    showAdvanced.value = true
    return
  }
  searchError.value = ''
  appliedBudget.value = min !== undefined || max !== undefined ? `¥${min ?? '0'} – ${max === undefined ? '∞' : '¥' + max}` : ''
  emit('search', { q: query.value.trim() || undefined, min_price: min, max_price: max })
}

function clearSearch() {
  query.value = ''
  minimum.value = ''
  maximum.value = ''
  applySearch()
}

function handleResultStatus(value: ResultStatusFilter) {
  emit('update:resultStatus', value)
  if (!['all', 'recommended'].includes(value)) {
    emit('update:aiRecommendedOnly', false)
    emit('update:keywordRecommendedOnly', false)
  }
}

function handleToggleAiRecommended(value: boolean) {
  emit('update:aiRecommendedOnly', value)
  if (value) {
    emit('update:keywordRecommendedOnly', false)
  }
}

function handleToggleKeywordRecommended(value: boolean) {
  emit('update:keywordRecommendedOnly', value)
  if (value) {
    emit('update:aiRecommendedOnly', false)
  }
}
</script>

<template>
  <form class="app-surface mb-3 p-3 sm:mb-6 sm:p-5" @submit.prevent="applySearch">
    <div class="mb-3 flex items-center gap-2">
      <Input v-model="query" type="search" inputmode="search" maxlength="120" class="min-w-0 text-base sm:text-sm"
        :aria-label="t('mobileNav.productSearch')" :placeholder="t('favorites.placeholder')"
        @update:model-value="(value) => { if (value === '') applySearch() }" />
      <Button type="submit" class="shrink-0 gap-1.5" :disabled="!props.selectedFile">
        <Search class="h-4 w-4" aria-hidden="true" />{{ t('mobileNav.search') }}
      </Button>
    </div>
    <div class="grid grid-cols-2 gap-3 xl:grid-cols-[minmax(0,2fr)_repeat(3,minmax(0,1fr))]">
      <div class="min-w-0 space-y-2">
        <Label class="text-xs font-semibold text-slate-500">{{ t('results.title') }}</Label>
        <Select
          :model-value="props.selectedFile || undefined"
          @update:model-value="(value) => emit('update:selectedFile', value as string)"
        >
          <SelectTrigger class="w-full" :disabled="isSelectDisabled">
            <span :class="labelClass" class="min-w-0 truncate">
              {{ selectedLabel }}
            </span>
          </SelectTrigger>
          <SelectContent>
            <SelectItem v-for="option in options" :key="option.value" :value="option.value">
              {{ option.label }}
            </SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div class="min-w-0 space-y-2">
        <Label for="result-status" class="text-xs font-semibold text-slate-500">{{ t('results.filters.resultStatus') }}</Label>
        <Select :model-value="props.resultStatus" @update:model-value="(value) => handleResultStatus(value as ResultStatusFilter)">
          <SelectTrigger id="result-status" class="w-full">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem v-for="status in resultStatuses" :key="status" :value="status">
              {{ t(`results.filters.statusOptions.${status}`) }}
            </SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div class="min-w-0 space-y-2" :class="{ 'hidden sm:block': !showAdvanced }">
        <Label class="text-xs font-semibold text-slate-500">{{ t('mobileNav.sortBy') }}</Label>
        <Select
          :model-value="props.sortBy"
          @update:model-value="(value) => emit('update:sortBy', value as any)"
        >
          <SelectTrigger class="w-full">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="crawl_time">{{ t('results.filters.sortByCrawlTime') }}</SelectItem>
            <SelectItem value="publish_time">{{ t('results.filters.sortByPublishTime') }}</SelectItem>
            <SelectItem value="price">{{ t('results.filters.sortByPrice') }}</SelectItem>
            <SelectItem value="keyword_hit_count">{{ t('results.filters.sortByKeywordHits') }}</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div class="min-w-0 space-y-2" :class="{ 'hidden sm:block': !showAdvanced }">
        <Label class="text-xs font-semibold text-slate-500">{{ t('results.filters.asc') }} / {{ t('results.filters.desc') }}</Label>
        <Select
          :model-value="props.sortOrder"
          @update:model-value="(value) => emit('update:sortOrder', value as any)"
        >
          <SelectTrigger class="w-full">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="desc">{{ t('results.filters.desc') }}</SelectItem>
            <SelectItem value="asc">{{ t('results.filters.asc') }}</SelectItem>
          </SelectContent>
        </Select>
      </div>
    </div>

    <div class="mt-2 flex min-h-9 flex-wrap items-center gap-2">
      <Button type="button" variant="ghost" size="sm" class="h-9 gap-1.5 px-2 sm:hidden"
        :aria-expanded="showAdvanced" aria-controls="advanced-result-filters" @click="showAdvanced = !showAdvanced">
        <SlidersHorizontal class="h-4 w-4" aria-hidden="true" />{{ t('mobileNav.filters') }}
      </Button>
      <span v-if="appliedBudget" class="text-xs font-medium text-blue-700">{{ appliedBudget }}</span>
    </div>
    <div id="advanced-result-filters" :class="{ 'hidden sm:block': !showAdvanced }">
      <div class="grid grid-cols-2 gap-3 sm:max-w-md">
        <div class="min-w-0 space-y-2">
          <Label for="result-min-price">{{ t('mobileNav.minimum') }}</Label>
          <Input id="result-min-price" v-model="minimum" type="number" inputmode="decimal" min="0" step="any" class="text-base sm:text-sm" />
        </div>
        <div class="min-w-0 space-y-2">
          <Label for="result-max-price">{{ t('mobileNav.maximum') }}</Label>
          <Input id="result-max-price" v-model="maximum" type="number" inputmode="decimal" min="0" step="any" class="text-base sm:text-sm" />
        </div>
      </div>
      <p v-if="searchError" class="mt-2 text-sm text-rose-700" role="alert">{{ searchError }}</p>
      <div class="mt-2 flex gap-2">
        <Button type="submit" variant="outline" size="sm" :disabled="!props.selectedFile">{{ t('mobileNav.applyBudget') }}</Button>
        <Button type="button" variant="ghost" size="sm" @click="clearSearch">{{ t('favorites.reset') }}</Button>
      </div>

    <div class="mt-4 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
      <div class="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
        <div class="flex items-center space-x-2">
          <Checkbox
            id="ai-recommended-only"
            :disabled="!allowRecommendedSource"
            :model-value="props.aiRecommendedOnly"
            @update:modelValue="(value) => handleToggleAiRecommended(value === true)"
          />
          <Label for="ai-recommended-only" class="cursor-pointer">{{ t('results.filters.aiOnly') }}</Label>
        </div>

        <div class="flex items-center space-x-2">
          <Checkbox
            id="keyword-recommended-only"
            :disabled="!allowRecommendedSource"
            :model-value="props.keywordRecommendedOnly"
            @update:modelValue="(value) => handleToggleKeywordRecommended(value === true)"
          />
          <Label for="keyword-recommended-only" class="cursor-pointer">{{ t('results.filters.keywordOnly') }}</Label>
        </div>

        <div class="flex items-center space-x-2">
          <Checkbox
            id="include-hidden"
            :model-value="props.includeHidden"
            @update:modelValue="(value) => emit('update:includeHidden', value === true)"
          />
          <Label for="include-hidden" class="cursor-pointer">{{ t('results.filters.includeHidden') }}</Label>
        </div>
      </div>

      <div class="flex flex-col gap-2 sm:flex-row sm:flex-wrap lg:justify-end">
        <Button type="button" @click="emit('refresh')" :disabled="props.isLoading">
          {{ t('common.refresh') }}
        </Button>

        <Button
          variant="outline"
          type="button"
          @click="emit('manage-blacklist')"
          :disabled="props.isLoading || !props.selectedFile"
        >
          {{ t('results.filters.manageBlacklist') }}
        </Button>

        <Button
          variant="outline"
          type="button"
          @click="emit('export')"
          :disabled="props.isLoading || !props.selectedFile"
        >
          {{ t('results.filters.exportCsv') }}
        </Button>

        <Button
          variant="destructive"
          type="button"
          @click="emit('delete')"
          :disabled="props.isLoading || !props.selectedFile"
        >
          {{ t('results.filters.deleteResult') }}
        </Button>
      </div>
    </div>
    </div>
  </form>
</template>
