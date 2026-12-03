import { createRouter, createWebHistory } from 'vue-router'

const diagnosis = () => import('@/views/ValidatedResearch.vue')

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/production-risk' },
    { path: '/overview', redirect: '/production-risk' },
    { path: '/production-risk', name: 'production-risk', component: () => import('@/views/ProvincialAtlas.vue'), meta: { title: '粮食生产风险', group: 'spatial' } },
    { path: '/risk-map', name: 'risk-map', component: () => import('@/views/ProvincialAtlas.vue'), meta: { title: '省级单产地图', group: 'spatial' } },
    { path: '/county-risk', name: 'county-risk', component: () => import('@/views/CountyRiskMap.vue'), meta: { title: '县级气候查询', group: 'spatial' } },
    { path: '/shap', name: 'shap', component: diagnosis, meta: { title: '特征贡献', group: 'diagnosis' } },
    { path: '/scenario', name: 'scenario', component: diagnosis, meta: { title: '条件情景', group: 'diagnosis' } },
    { path: '/pathway', name: 'pathway', component: diagnosis, meta: { title: '复核规则', group: 'diagnosis' } },
    { path: '/research', name: 'research', component: diagnosis, meta: { title: '模型与验证', group: 'workbench' } },
    { path: '/data-lab', name: 'data-lab', component: () => import('@/views/DataLab.vue'), meta: { title: '数据质检与导出', group: 'workbench' } },
    { path: '/monitor', redirect: '/research' },
    { path: '/chat', name: 'chat', component: () => import('@/views/ChatAssistant.vue'), meta: { title: '知识助手', group: 'workbench' } },
  ],
  scrollBehavior(to, from, saved) {
    if (saved) return saved
    if (to.path !== from.path) return { top: 0 }
  },
})
router.afterEach(to => { document.title = `${to.meta.title || '科研工作台'} · 禾衡` })

export default router
