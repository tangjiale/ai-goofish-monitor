import type { ResultItem } from '@/types/result.d.ts'
import { http } from '@/lib/http'
export async function getBuyableCandidates(params: { q?: string; page?: number; limit?: number } = {}): Promise<{ total_items: number; page: number; limit: number; items: ResultItem[] }> {
  return await http('/api/results/candidates', { params: params as Record<string, any> })
}
