import { reactive } from 'vue'
import { useI18n } from 'vue-i18n'
import { toast } from '@/components/ui/toast'
import { setFavorite } from '@/api/favorites'
import type { ResultItem } from '@/types/result.d.ts'

export function useFavoriteAction() {
  const { t } = useI18n()
  const pendingFavorites = reactive(new Set<string>())

  async function toggleFavorite(item: ResultItem, filename: string): Promise<boolean | undefined> {
    const id = String(item.商品信息.商品ID || '')
    if (!id || pendingFavorites.has(id)) return
    pendingFavorites.add(id)
    try {
      const { favorited } = await setFavorite(id, filename, !item._favorited)
      toast({ title: t(favorited ? 'favorites.added' : 'favorites.removed') })
      return favorited
    } catch {
      toast({ title: t('favorites.failed'), variant: 'destructive' })
    } finally {
      pendingFavorites.delete(id)
    }
  }

  return { pendingFavorites, toggleFavorite }
}
