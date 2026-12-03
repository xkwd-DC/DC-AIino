<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchHealth } from '@/api/health'

const route = useRoute()
const router = useRouter()
const groups = [
  { key: 'spatial', label: '粮食风险分析', path: '/production-risk' },
  { key: 'diagnosis', label: '归因看板', path: '/shap' },
  { key: 'diagnosis', label: '情景模拟', path: '/scenario' },
  { key: 'workbench', label: '研究与数据工作台', path: '/research' },
]
const pages = computed(() => router.getRoutes().filter(page =>
  page.meta.group === route.meta.group
  && !['shap', 'scenario'].includes(String(page.name))
  && (page.name !== 'chat' || route.name === 'chat')))
const activePath = computed(() => {
  if (route.meta.group === 'diagnosis') return route.path === '/scenario' ? '/scenario' : '/shap'
  return groups.find(group => group.key === route.meta.group)?.path
})
const health = ref('正在连接服务')
onMounted(async () => {
  try {
    const response = await fetchHealth()
    health.value = response.status === 'ok' ? '服务已连接' : '服务异常'
  } catch {
    health.value = '服务连接失败'
  }
})

function destination(path: string) {
  const query: Record<string, string> = {}
  const { province, year } = route.query
  if (path === route.path) return route.fullPath
  const isAtlas = ['/production-risk', '/risk-map'].includes(path)
  if ((isAtlas || ['/shap', '/scenario', '/pathway', '/research'].includes(path)) && route.name !== 'county-risk') {
    if (typeof province === 'string' && /^\d{6}$/.test(province)) query.province = province
    if (typeof year === 'string' && /^\d{4}$/.test(year)) query.year = year
  }
  return { path, query }
}
</script>

<template>
  <a href="#app-main" class="sr-only sr-only-focusable">跳转到主要内容</a>
  <header class="masthead">
    <div class="mast-inner">
      <router-link to="/production-risk" class="brand" aria-label="禾衡首页">
        <img src="/favicon.svg" alt="" width="38" height="38" />
        <h1 class="brand-name">禾衡</h1><span class="brand-scope">粮食生产与气候研究</span>
      </router-link>
      <nav aria-label="主导航" class="primary-nav">
        <router-link v-for="group in groups" :key="group.path" :to="destination(group.path)"
          :class="{ current: activePath === group.path }"
          :aria-current="activePath === group.path ? 'true' : undefined">{{ group.label }}</router-link>
      </nav>
      <span class="health" role="status"><i :class="{ online: health === '服务已连接' }" aria-hidden="true"></i>{{ health }}</span>
    </div>
    <nav aria-label="模块导航" class="secondary-nav">
      <div class="sub-inner">
        <router-link v-for="page in pages" :key="page.path" :to="destination(page.path)">{{ page.meta.title }}</router-link>
      </div>
    </nav>
  </header>
  <main id="app-main" tabindex="-1"><router-view /></main>
</template>

<style scoped>
.masthead { background: var(--bg-2); border-bottom: 1px solid var(--border-strong); }
.mast-inner, .sub-inner { max-width: 1600px; margin: auto; padding: 0 clamp(12px, 3vw, 48px); display: flex; align-items: center; }
.mast-inner { gap: clamp(16px, 4vw, 64px); min-height: 68px; }
.brand { display: inline-flex; align-items: center; gap: 10px; flex-shrink: 0; }
.brand-name { font: 600 24px var(--font-serif); letter-spacing: .09em; }
.brand-scope { color: var(--text-2); font-size: 13px; padding-left: 12px; margin-left: 3px; border-left: 1px solid var(--border-strong); }
.primary-nav, .sub-inner { display: flex; flex-wrap: wrap; }
.primary-nav { align-self: stretch; gap: clamp(14px, 2.5vw, 40px); }
.primary-nav a, .sub-inner a { display: inline-flex; align-items: center; color: var(--text-2); }
.primary-nav a { border-bottom: 3px solid transparent; padding: 6px 0 3px; font-size: 15px; }
.primary-nav .current { border-color: var(--green); color: var(--text); font-weight: 600; }
.primary-nav a:hover, .sub-inner a:hover { color: var(--text); }
.secondary-nav { background: var(--bg); border-top: 1px solid var(--border); }
.sub-inner { min-height: 44px; gap: 12px; }
.sub-inner a { font-size: 13px; padding: 3px 10px; border-radius: var(--r-sm); }
.sub-inner a:first-child { margin-left: -2px; }
.sub-inner a.router-link-exact-active { color: var(--green-bright); background: var(--bg-elev); }
.health { margin-left: auto; display: inline-flex; align-items: center; gap: 7px; font-size: 12px; white-space: nowrap; color: var(--text-2); }
.health i { width: 7px; height: 7px; border-radius: 50%; background: var(--amber); }
.health i.online { background: var(--green); }
main { min-width: 0; flex: 1; }
@media (max-width: 900px) {
  .brand-scope { display: none; }
}
@media (max-width: 660px) {
  .mast-inner { flex-wrap: wrap; gap: 0; padding-top: 9px; }
  .brand img { width: 30px; height: 30px; }
  .brand-name { font-size: 20px; }
  .brand-scope { display: inline; font-size: 12px; }
  .primary-nav { order: 3; flex-basis: 100%; gap: 16px; }
  .primary-nav { column-gap: 10px; }
  .primary-nav a { min-height: 42px; font-size: 13px; }
  .sub-inner { gap: 6px; }
}
</style>
