<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { ChevronDown } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { useFavoriteAction } from '@/composables/useFavoriteAction'
import { useResults } from '@/composables/useResults'
import ResultsFilterBar from '@/components/results/ResultsFilterBar.vue'
import ResultsGrid from '@/components/results/ResultsGrid.vue'
import ResultsInsightsPanel from '@/components/results/ResultsInsightsPanel.vue'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { toast } from '@/components/ui/toast'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'

const { t } = useI18n()

const {
  files,
  selectedFile,
  results,
  insights,
  totalItems,
  page,
  pageCount,
  productFilters,
  fetchResults,
  filters,
  isLoading,
  error,
  refreshResults,
  exportSelectedResults,
  deleteSelectedFile,
  toggleItemBlock,
  blacklistKeywords,
  isSavingBlacklist,
  saveBlacklistRules,
  fileOptions,
  isFileOptionsReady,
} = useResults()

const { pendingFavorites, toggleFavorite } = useFavoriteAction()
async function handleFavorite(item: (typeof results.value)[number]) {
  const filename = selectedFile.value
  if (!filename) return
  const saved = await toggleFavorite(item, filename)
  if (saved === undefined) return
  const id = String(item.商品信息.商品ID)
  results.value.forEach((entry) => {
    if (String(entry.商品信息.商品ID) === id) entry._favorited = saved
  })
}

const resultList = ref<HTMLElement | null>(null)
const showInsights = ref(false)

async function goToPage(target: number) {
  if (isLoading.value || target < 1 || target > pageCount.value) return
  page.value = target
  await fetchResults()
  await nextTick()
  resultList.value?.scrollIntoView({ block: 'start' })
}

const isDeleteDialogOpen = ref(false)
const isBlacklistDialogOpen = ref(false)
const blacklistDraft = ref('')

const selectedTaskLabel = computed(() => {
  if (!selectedFile.value || fileOptions.value.length === 0) return null
  const match = fileOptions.value.find((option) => option.value === selectedFile.value)
  if (!match) return null
  return match.taskName || null
})

const deleteConfirmText = computed(() => {
  return selectedTaskLabel.value
    ? t('results.filters.deleteDialogWithTask', { task: selectedTaskLabel.value })
    : t('results.filters.deleteDialogFallback')
})

function openDeleteDialog() {
  if (!selectedFile.value) {
    toast({
      title: t('results.filters.noResultToDelete'),
      variant: 'destructive',
    })
    return
  }
  isDeleteDialogOpen.value = true
}

function openBlacklistDialog() {
  if (!selectedFile.value) {
    toast({
      title: t('results.filters.noResultSelected'),
      variant: 'destructive',
    })
    return
  }
  blacklistDraft.value = blacklistKeywords.value.join('\n')
  isBlacklistDialogOpen.value = true
}

function handleExportResults() {
  if (!selectedFile.value) {
    toast({
      title: t('results.filters.noResultToExport'),
      variant: 'destructive',
    })
    return
  }
  exportSelectedResults()
}

async function handleDeleteResults() {
  if (!selectedFile.value) return
  try {
    await deleteSelectedFile(selectedFile.value)
    toast({ title: t('results.filters.resultDeleted') })
  } catch (e) {
    toast({
      title: t('results.filters.deleteFailed'),
      description: (e as Error).message,
      variant: 'destructive',
    })
  } finally {
    isDeleteDialogOpen.value = false
  }
}

function parseBlacklistKeywords(input: string) {
  return input
    .split(/[\n,，]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

async function handleSaveBlacklistRules() {
  try {
    await saveBlacklistRules(parseBlacklistKeywords(blacklistDraft.value))
    toast({ title: t('results.filters.blacklistSaved') })
    isBlacklistDialogOpen.value = false
  } catch (e) {
    toast({
      title: t('results.filters.blacklistSaveFailed'),
      description: (e as Error).message,
      variant: 'destructive',
    })
  }
}
</script>

<template>
  <div>
    <h1 class="mb-3 text-xl font-bold text-gray-800 md:mb-6 md:text-2xl">
      {{ t('results.title') }}
    </h1>

    <div v-if="error" class="app-alert-error mb-4" role="alert">
      <strong class="font-bold">{{ t('common.error') }}</strong>
      <span class="block sm:inline">{{ error.message }}</span>
    </div>

    <ResultsFilterBar
      :files="files"
      :file-options="fileOptions"
      :is-ready="isFileOptionsReady"
      v-model:selectedFile="selectedFile"
      v-model:aiRecommendedOnly="filters.ai_recommended_only"
      v-model:keywordRecommendedOnly="filters.keyword_recommended_only"
      v-model:includeHidden="filters.include_hidden"
      v-model:resultStatus="filters.result_status"
      v-model:sortBy="filters.sort_by"
      v-model:sortOrder="filters.sort_order"
      :is-loading="isLoading"
      @search="(value) => Object.assign(productFilters, { q: value.q, min_price: value.min_price, max_price: value.max_price })"
      @refresh="refreshResults"
      @manage-blacklist="openBlacklistDialog"
      @export="handleExportResults"
      @delete="openDeleteDialog"
    />

    <Button
      v-if="insights" variant="outline" class="mb-3 h-10 gap-1.5 md:hidden"
      :aria-expanded="showInsights" aria-controls="market-insights" @click="showInsights = !showInsights"
    >
      {{ t('mobileNav.insights') }}
      <ChevronDown class="h-4 w-4" :class="{ 'rotate-180': showInsights }" aria-hidden="true" />
    </Button>
    <div id="market-insights" :class="{ 'hidden md:block': !showInsights }">
      <ResultsInsightsPanel :insights="insights" :selected-task-label="selectedTaskLabel" />
    </div>

    <section ref="resultList" class="scroll-mt-20" :aria-label="t('results.title')">
      <p v-if="!isLoading && selectedFile" role="status" class="mb-3 text-sm text-slate-600">
        {{ t('favorites.count', { count: totalItems }) }}
      </p>
      <ResultsGrid
        :results="results"
        :is-loading="isLoading"
        :pending-favorites="pendingFavorites"
        show-favorite
        @toggle-block="toggleItemBlock"
        @toggle-favorite="handleFavorite"
      />
      <nav v-if="pageCount > 1" :aria-label="t('mobileNav.pagination')" class="mt-5 flex flex-wrap items-center justify-center gap-3">
        <Button variant="outline" :disabled="page <= 1 || isLoading" @click="goToPage(page - 1)">{{ t('favorites.previous') }}</Button>
        <span class="text-sm text-slate-600">{{ t('favorites.page', { page, pages: pageCount }) }}</span>
        <Button variant="outline" :disabled="page >= pageCount || isLoading" @click="goToPage(page + 1)">{{ t('favorites.next') }}</Button>
      </nav>
    </section>

    <Dialog v-model:open="isDeleteDialogOpen">
      <DialogContent class="sm:max-w-[420px]">
        <DialogHeader>
          <DialogTitle>{{ t('results.filters.deleteDialogTitle') }}</DialogTitle>
          <DialogDescription>
            {{ deleteConfirmText }}
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" @click="isDeleteDialogOpen = false">{{ t('common.cancel') }}</Button>
          <Button variant="destructive" :disabled="isLoading" @click="handleDeleteResults">
            {{ t('results.filters.confirmDelete') }}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>

    <Dialog v-model:open="isBlacklistDialogOpen">
      <DialogContent class="sm:max-w-[520px]">
        <DialogHeader>
          <DialogTitle>{{ t('results.filters.blacklistDialogTitle') }}</DialogTitle>
          <DialogDescription>
            {{ t('results.filters.blacklistDialogDescription') }}
          </DialogDescription>
        </DialogHeader>
        <div class="space-y-2">
          <label class="text-sm font-medium text-slate-700">
            {{ t('results.filters.blacklistRulesLabel') }}
          </label>
          <Textarea
            v-model="blacklistDraft"
            class="min-h-[180px]"
            :placeholder="t('results.filters.blacklistRulesPlaceholder')"
          />
          <p class="text-xs leading-5 text-slate-500">
            {{ t('results.filters.blacklistRulesHint') }}
          </p>
        </div>
        <DialogFooter>
          <Button variant="outline" @click="isBlacklistDialogOpen = false">{{ t('common.cancel') }}</Button>
          <Button :disabled="isSavingBlacklist" @click="handleSaveBlacklistRules">
            {{ t('results.filters.confirmBlacklistSave') }}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>
