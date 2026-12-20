<script setup lang="ts">
import { Layers, ListTodo, Menu, Star } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import TheHeader from '@/components/layout/TheHeader.vue'
import TheSidebar from '@/components/layout/TheSidebar.vue'
import { useMobileNav } from '@/composables/useMobileNav'

const { isMobileNavOpen, closeMobileNav, openMobileNav } = useMobileNav()
const { t } = useI18n()
const mobileLinks = [
  { to: '/results', label: 'mobileNav.find', icon: Layers },
  { to: '/candidates', label: '可买候选', icon: Layers },
  { to: '/favorites', label: 'sidebar.favorites', icon: Star },
  { to: '/tasks', label: 'mobileNav.tasks', icon: ListTodo },
]
</script>

<template>
  <div class="relative min-h-screen w-full flex flex-col bg-background selection:bg-primary/15">
    <a
      href="#main-content"
      class="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-[120] focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-primary-foreground"
    >
      {{ t('common.skipToContent') }}
    </a>

    <!-- 背景装饰渐变 -->
    <div aria-hidden="true" class="fixed inset-0 pointer-events-none overflow-hidden">
      <div class="absolute -top-[10%] -left-[10%] h-[40%] w-[40%] rounded-full bg-primary/5 blur-[120px] animate-pulse motion-reduce:animate-none"></div>
      <div class="absolute top-[20%] -right-[5%] w-[30%] h-[35%] rounded-full bg-blue-400/5 blur-[100px]"></div>
      <div class="absolute -bottom-[10%] left-[20%] w-[35%] h-[35%] rounded-full bg-emerald-400/5 blur-[100px]"></div>
    </div>

    <!-- Header -->
    <TheHeader class="sticky top-0 z-50 glass" />

    <transition name="mobile-nav">
      <div v-if="isMobileNavOpen" class="fixed inset-0 z-[90] md:hidden">
        <button
          type="button"
          class="absolute inset-0 bg-slate-950/25 backdrop-blur-[2px]"
          :aria-label="t('common.close')"
          @click="closeMobileNav"
        />
        <aside class="relative h-full w-72 max-w-[85vw] overflow-y-auto border-r border-slate-200/60 bg-white/90 p-4 shadow-2xl backdrop-blur-xl">
          <TheSidebar class="pt-16" @navigate="closeMobileNav" />
        </aside>
      </div>
    </transition>

    <div class="flex flex-grow relative z-10">
      <!-- Sidebar -->
      <aside class="hidden md:block w-64 flex-shrink-0 border-r border-slate-200/60 bg-white/40 backdrop-blur-sm">
        <TheSidebar class="sticky top-16 h-[calc(100vh-4rem)] p-4" />
      </aside>

      <!-- Main Content Area -->
      <main id="main-content" tabindex="-1" class="min-w-0 flex-grow overflow-x-hidden p-4 pb-[calc(5rem+env(safe-area-inset-bottom,0px))] focus:outline-none md:p-8">
        <div class="max-w-7xl mx-auto animate-fade-in">
          <RouterView v-slot="{ Component }">
            <transition name="page" mode="out-in">
              <component :is="Component" />
            </transition>
          </RouterView>
        </div>
      </main>
    </div>
    <nav
      class="fixed inset-x-0 bottom-0 z-[60] grid grid-cols-4 border-t border-slate-200 bg-white/95 px-2 pt-1 pb-[calc(.25rem+env(safe-area-inset-bottom,0px))] backdrop-blur-md md:hidden"
      :aria-label="t('mobileNav.label')"
    >
      <RouterLink
        v-for="item in mobileLinks" :key="item.to" :to="item.to"
        class="flex min-h-[52px] flex-col items-center justify-center gap-1 rounded-lg text-[11px] font-medium text-slate-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary"
        active-class="bg-primary/10 !text-blue-700"
      >
        <component :is="item.icon" class="h-5 w-5" aria-hidden="true" />
        {{ t(item.label) }}
      </RouterLink>
      <button
        type="button" class="flex min-h-[52px] flex-col items-center justify-center gap-1 rounded-lg text-[11px] font-medium text-slate-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary"
        :aria-expanded="isMobileNavOpen" @click="openMobileNav"
      >
        <Menu class="h-5 w-5" aria-hidden="true" />
        {{ t('mobileNav.more') }}
      </button>
    </nav>
  </div>
</template>

<style scoped>
.page-enter-active,
.page-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.page-enter-from {
  opacity: 0;
  transform: translateY(10px);
}

.page-leave-to {
  opacity: 0;
  transform: translateY(-10px);
}

.mobile-nav-enter-active,
.mobile-nav-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.mobile-nav-enter-from,
.mobile-nav-leave-to {
  opacity: 0;
  transform: translateX(-12px);
}

@media (prefers-reduced-motion: reduce) {
  .page-enter-active,
  .page-leave-active,
  .mobile-nav-enter-active,
  .mobile-nav-leave-active {
    transition: none;
  }

  .page-enter-from,
  .page-leave-to,
  .mobile-nav-enter-from,
  .mobile-nav-leave-to {
    opacity: 1;
    transform: none;
  }
}
</style>
