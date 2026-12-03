# -*- coding: utf-8 -*-
"""系统技术架构图（网站前后端实现 + 部署形态）。矢量输出 SVG/PDF，600dpi PNG 预览。"""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.path import Path as MPath
from matplotlib import font_manager

OUT = Path(__file__).resolve().parent
font_manager.fontManager.addfont('C:/Windows/Fonts/simhei.ttf')
plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['SimHei', 'DejaVu Sans'],
                     'font.size': 7, 'svg.fonttype': 'none', 'pdf.fonttype': 42})

W, H = 172.0, 138.0
fig = plt.figure(figsize=(6.299, 6.299 * H / W))  # 16 cm wide
ax = fig.add_axes([0, 0, 1, 1])
ax.set(xlim=(0, W), ylim=(H, 0))
ax.axis('off')

INK = '#203448'; MUTED = '#596C7A'; BLUE = '#376584'; GREEN = '#477467'
EDGE = '#BCCBD5'; GROUP = '#F6F8FA'; GROUP2 = '#F3F7F4'

def T(x, y, s, size=6.2, color=INK, ha='left', weight='normal'):
    ax.text(x, y, s, fontsize=size, color=color, ha=ha, va='center',
            weight=weight, linespacing=1.18)

def rect(x, y, w, h, fill='white', edge=EDGE, lw=.6, r=1.2, ls='-'):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle='round,pad=0,rounding_size=%s' % r,
                                facecolor=fill, edgecolor=edge, linewidth=lw, linestyle=ls))

def arrow(pts, color=BLUE, style='-|>', lw=.75, ls='-', ms=5.5):
    path = MPath(pts, [MPath.MOVETO] + [MPath.LINETO] * (len(pts) - 1))
    ax.add_patch(FancyArrowPatch(path=path, arrowstyle=style, mutation_scale=ms,
                                 linewidth=lw, color=color, linestyle=ls,
                                 shrinkA=0, shrinkB=0))

def group(y, h, num, title, en, fill=GROUP):
    rect(4, y, 164, h, fill=fill, edge='none')
    T(8, y + 4.6, num, 6.6, BLUE, weight='bold')
    T(15, y + 4.6, title, 8.2, weight='bold')
    T(164, y + 4.6, en, 5.4, MUTED, ha='right')

def card(x, y, w, h, title, lines):
    rect(x, y, w, h)
    T(x + 3, y + 3.4, title, 7.4, weight='bold')
    for i, ln in enumerate(lines):
        T(x + 3, y + 6.9 + i * 2.55, ln, 6.0, MUTED)

# ---------------- 01 客户端层 ----------------
group(3, 24, '01', '客户端层 · 浏览器单页应用（Vue 3.5 + TypeScript 5.6）', 'CLIENT · SPA')
card(8, 12, 52, 12, '视图层', ['Vue 3.5 · TypeScript 5.6', 'ECharts 5.5 地图与曲线'])
card(64, 12, 52, 12, '路由与状态', ['Vue Router 4.4 页面路由', 'Pinia 2.2 全局状态'])
card(120, 12, 48, 12, '请求与构建', ['axios 1.7（相对路径 /api）', 'Vite 5.4 打包 → dist'])

arrow([(86, 27), (86, 33)], style='<|-|>')
T(89, 30.2, 'HTTP / JSON · 同源 /api', 5.8, MUTED)

# ---------------- 02 接口与应用层 ----------------
group(33, 40.2, '02', '接口与应用层 · Flask 3.0.3（Python 3.10）', 'API / APPLICATION')
card(8, 42, 40, 12, '/api/v12', ['省级查询 · 冻结推理', '评估与复现包'])
card(52, 42, 36, 12, '/api/counties', ['县级地图快照', '选县明细与归因'])
card(92, 42, 34, 12, '/api/rag', ['知识库检索问答', 'BGE-M3 + 向量库'])
card(130, 42, 34, 12, '/api/graph', ['知识图谱检索', '实体与关系'])
card(8, 57, 80, 11.6, '安全与请求治理', ['CORS 白名单 · flask-limiter 限流', 'CSP / HSTS / X-Frame-Options'])
card(92, 57, 72, 11.6, '运行与托管', ['waitress 多线程 · 单端口 8000', '前端 dist 与 /api 同源 · gunicorn 预案'])
T(8, 71.2, '其他蓝图：/api/research（模型卡 / 复现）· /api/ingest（数据质检）· /api/growth（玉米长势）', 5.5, MUTED)

arrow([(86, 73.2), (86, 77)], style='<|-|>')
T(89, 75.1, '请求分发', 5.8, MUTED)

# ---------------- 03 服务与模型层 ----------------
group(77, 23, '03', '服务与模型层', 'DOMAIN SERVICES', fill=GROUP2)
card(8, 86, 37, 11, '省级推理', ['冻结 XGBoost + TreeSHAP', '哈希与特征序校验'])
card(48.5, 86, 37, 11, '县级查询', ['county_repo 只读', 'SQLite（mode=ro）'])
card(89, 86, 37, 11, '知识服务', ['BGE-M3 + ChromaDB', 'DeepSeek API 兼容协议'])
card(129.5, 86, 37, 11, '复核与导出', ['模型卡 · 复现包', '数据质检与导出'])

arrow([(86, 100), (86, 105.5)], style='<|-|>')
T(89, 102.7, '只读访问', 5.8, MUTED)

# ---------------- 04 数据与模型资产 ----------------
group(105.5, 18, '04', '数据与模型资产（只读）', 'DATA & MODEL ASSETS')
assets = [
    ('省级面板', ['panel.parquet', '403 省年 · 2011—2023']),
    ('冻结模型', ['xgb_before_20xx.json', 'integrity.json 哈希']),
    ('县级面板', ['county.db', '1,199 县 × 12 年']),
    ('空间数据', ['GeoJSON', '行政区划边界']),
    ('知识库', ['chroma_db', '文献与向量']),
]
x = 8.0
for title, lines in assets:
    rect(x, 112.2, 30, 9.8)
    T(x + 2.5, 114.9, title, 6.4, weight='bold')
    T(x + 2.5, 117.8, lines[0], 5.8, MUTED)
    T(x + 2.5, 120.1, lines[1], 5.8, MUTED)
    x += 32.5

# ---------------- 05 研究侧 / 部署 ----------------
rect(4, 128, 80, 10, fill='#FAFBFC', edge=EDGE, ls=(0, (3, 2)))
T(8, 131.0, '离线研究端（研究侧）', 6.4, weight='bold')
T(8, 134.4, '重建 → 冻结训练 / 验证 → 协议·预测·SHAP → 哈希发布', 5.7, MUTED)
rect(88, 128, 80, 10, fill='#F0F4F7', edge=EDGE)
T(92, 131.0, '在线部署（运行侧）', 6.4, weight='bold')
T(92, 134.4, 'Windows 单机 · 端口 8000 · 无 GPU · 局域网可选', 5.7, MUTED)

arrow([(55, 128), (55, 123.8)], style='-|>', color=GREEN, ls=(0, (2.2, 1.6)))
T(57.5, 126.1, '冻结产物发布', 5.4, MUTED)

fig.savefig(OUT / 'system-arch.svg', facecolor='white')
fig.savefig(OUT / 'system-arch.pdf', facecolor='white')
fig.savefig(OUT / 'system-arch.png', dpi=600, facecolor='white')
plt.close(fig)
print('saved', OUT)