import { http } from '@/lib/http'
import type { ResultItem, ResultStatusFilter } from '@/types/result.d.ts'

export type FavoriteSort = 'recent' | 'price_asc' | 'price_desc'

export function getFavorites(params: {
  keyword: string
  filename?: string
  result_status: ResultStatusFilter
  sort: FavoriteSort
  page: number
}): Promise<{ items: ResultItem[]; total_items: number; file_options: { value: string; label: string }[] }> {
  return http('/api/results/favorites', { params })
}

export function setFavorite(itemId: string, filename: string, favorite: boolean): Promise<{ favorited: boolean }> {
  const url = `/api/results/favorites/${encodeURIComponent(itemId)}`
  if (!favorite) return http(url, { method: 'DELETE' })
  return http(url, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ filename }),
  })
}
