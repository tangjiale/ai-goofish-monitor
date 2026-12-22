import type { ResultItem } from '@/types/result.d.ts'
import { http } from '@/lib/http'
export type CandidateCategory = 'all' | 'buyable' | 'needs_review'
export async function getBuyableCandidates(params: { q?: string; page?: number; limit?: number; category?: CandidateCategory } = {}): Promise<{ total_items: number; page: number; limit: number; items: ResultItem[]; counts: { buyable: number; needs_review: number } }> {
  return await http('/api/results/candidates', { params })
}
