# 禾衡网页版 · 系统本体（copyright 分支）

本分支只放**系统相关的代码文件与系统文档**，供撰写材料时对照引用。数据、模型产物、实验、封存脚本、论文与项目材料一律不放。

## 来源

| 项 | 值 |
|---|---|
| 源 | `D:\DC\DC-AIino` 工作区（省级 v12，2026-11-04 起） |
| 基线 | HEAD `58d7e33` + 未提交的 v12 改造（最后落盘 2026-11-07 19:03） |
| 完整快照 | `D:\DC\outputs\dc-web-v12-snapshot-2026-12-03`（1,026 文件 / 54.8 MB，含数据与模型） |
| 本分支规模 | 182 个文件 / 2.9 MB，其中代码 133 个文件 / 27,776 行 |

## 放进来的是什么

| 目录 | 内容 | 文件 | 行数 |
|---|---|---:|---:|
| `backend\` | Flask 入口、10 个 API 模块、6 个服务、RAG/图谱/评测、测试、模型卡 md、`schema.sql` | 96 | 12,656 |
| `frontend\` | `src\` 全部 Vue/TS、`index.html`、Vite 与 TS 配置、`package.json` | 52 | 13,351 |
| `deploy\` | `serve_local.ps1`、`nginx.conf`、`start_site.cmd`、便携打包脚本 | 7 | 1,317 |
| `scripts\` | v12 两条链路：`rebuild_provincial_v12.py`、`train_provincial_v12.py` 及依赖清单 | 4 | 336 |
| `docs\` | 11 份系统文档 + 2 张架构图（png/svg/pdf）与绘图脚本 | 18 | 116 |
| 根文件 | `README.md`、`requirements-provincial-v12.txt`、`.python-version`、`.env.example`、`.gitignore`、`MANIFEST.md`、`代码清单.csv` | — | — |

系统文档 11 份：根 `README.md`、`provincial-v12.md`、`11_数据集说明_v1`、`11_数据集说明_v2`、`12_系统开发执行计划`、`15_训练复现指南`、`17_韧性规则引擎说明`、`24_数据资产盘点`、`25_县级站点层_M07`、`m08-data-lab-design`、`CHANGELOG`、`10_域名备案与部署清单`。

## 没放进来的是什么

| 排除 | 例子 | 理由 |
|---|---|---|
| 数据与模型产物 | `data\interim\provincial_v12\`、`backend\models\*.pkl/.h5/.json`、`*.db` | 不是代码，体积大，已在完整快照里 |
| 构建产物与静态资源 | `frontend\dist\`、`frontend\public\maps\` | 构建生成 / 地图数据 |
| 实验与封存 | `experiments\`、`legacy\` | 研究过程与旧入口存档 |
| 论文与项目材料 | `docs\01_论文*`、`02_论文*`、`03/04_大创*`、`07/08 任务分工`、`23_软著*`、`docs\paper\` | 与系统本体无关 |
| 演示与视频 | `demo*\`、`promo-video\`、`slidev\` | 物料 |
| 其他 | `screenshots\`、`CLAUDE.md`、`EVAL_BRIEFING.md`、`docs\README.md`（目录索引已指向被排除的目录） | 旧界面截图 / 工作流说明 |

## 想跑起来还缺什么

本分支是"读代码、写材料"用的，不含运行数据。要真起服务，需要从 `main` 或完整快照补：

1. `backend\models\`（模型与预处理器，含 `provincial_v12\` 冻结产物）
2. `backend\data\grain.db`、`county.db`
3. `frontend\dist\`（或 `npm ci && npm run build`）

## 读代码的顺序

1. `backend\app.py` — 入口、蓝图注册、安全头与限流
2. `backend\api\provincial_v12_api.py` — `/api/v12/*` 契约
3. `backend\services\provincial_v12.py` — 推理、特征顺序、边际范围校验
4. `backend\services\provincial_observations.py` — 观测查询与来源披露
5. `scripts\data\rebuild_provincial_v12.py` → `scripts\train_provincial_v12.py`
6. `frontend\src\router\index.ts` — 九个入口
7. `frontend\src\views\ProvincialAtlas.vue` — 主页面
8. `docs\provincial-v12.md` — 研究契约与边界

## 代码清单.csv

133 条记录：相对路径、分组、行数、字节、SHA-256 前 16 位。
