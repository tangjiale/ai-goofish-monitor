<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { Check, ChevronDown, CircleHelp, ListChecks, X } from 'lucide-vue-next'
import type { HardConditionCheck, HardConditionStatus } from '@/types/result.d.ts'

const props = defineProps<{ checks?: HardConditionCheck[] }>()
const { t } = useI18n()
const data = computed(() => Array.isArray(props.checks) ? props.checks : [])
const labels: Record<HardConditionStatus, { icon: typeof Check; css: string }> = {
  met: { icon: Check, css: 'bg-emerald-50 text-emerald-800' },
  unmet: { icon: X, css: 'bg-rose-50 text-rose-800' },
  unknown: { icon: CircleHelp, css: 'bg-amber-50 text-amber-800' },
}
const counts = computed(() => data.value.reduce((out, check) => {
  out[check.status]++
  return out
}, { met: 0, unmet: 0, unknown: 0 }))
const items = computed(() => {
  const order = { unmet: 0, unknown: 1, met: 2 }
  return [...data.value].sort((a, b) => order[a.status] - order[b.status])
})
</script>

<template>
  <details v-if="items.length" class="group/checks rounded-xl border border-slate-200 bg-white">
    <summary class="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-xl px-3 py-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary [&::-webkit-details-marker]:hidden">
      <ListChecks class="h-4 w-4 shrink-0 text-slate-600" aria-hidden="true" />
      <div class="min-w-0 flex-1">
        <p class="text-xs font-semibold text-slate-800">{{ t('hardChecks.title') }}</p>
        <div class="mt-1 flex flex-wrap gap-x-2 gap-y-0.5 text-[11px] leading-4">
          <span v-if="counts.unmet" class="font-semibold text-rose-800">{{ t('hardChecks.unmetCount', { count: counts.unmet }) }}</span>
          <span v-if="counts.unknown" class="font-semibold text-amber-800">{{ t('hardChecks.unknownCount', { count: counts.unknown }) }}</span>
          <span v-if="counts.met" class="font-semibold text-emerald-800">{{ t('hardChecks.metCount', { count: counts.met }) }}</span>
        </div>
      </div>
      <ChevronDown class="h-4 w-4 shrink-0 text-slate-500 group-open/checks:rotate-180" aria-hidden="true" />
    </summary>

    <ul class="divide-y divide-slate-100 border-t border-slate-100 px-3">
      <li v-for="item in items" :key="item.condition" class="py-2.5">
        <div class="flex items-start gap-2">
          <span class="inline-flex shrink-0 items-center gap-0.5 rounded-md px-1.5 py-0.5 text-[10px] font-semibold" :class="labels[item.status].css">
            <component :is="labels[item.status].icon" class="h-3 w-3" aria-hidden="true" />
            {{ t(`hardChecks.${item.status}`) }}
          </span>
          <p class="min-w-0 flex-1 break-words text-xs font-medium text-slate-800">{{ item.condition }}</p>
        </div>
        <p class="mt-1 break-words text-[11px] leading-relaxed text-slate-600">
          <template v-if="item.evidence">
            <span class="font-semibold">{{ t(`hardChecks.source.${item.source}`, { index: item.image_index }) }}：</span>
            {{ item.evidence }}
          </template>
          <template v-else>{{ item.note || t('hardChecks.noEvidence') }}</template>
        </p>
      </li>
    </ul>
    <p class="border-t border-slate-100 px-3 py-2 text-[10px] leading-relaxed text-slate-600">{{ t('hardChecks.disclaimer') }}</p>
  </details>
  <p v-else class="rounded-lg bg-slate-50 px-3 py-2 text-[11px] text-slate-600">{{ t('hardChecks.notRecorded') }}</p>
</template>
