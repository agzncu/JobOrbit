# JobOrbit 技术架构

JobOrbit 的主工作台与简历工作台采用不同的前端实现，共用同一个 FastAPI 服务。开发时可以单独修改其中一个页面，发布时将两者装入同一个 Windows 桌面包。

```mermaid
flowchart TD
  desktop["Electron 桌面窗口"] --> web["主工作台 · HTML / CSS / JavaScript"]
  desktop --> browser["招聘浏览器与填表"]
  web <-->|iframe / postMessage| vue["我的简历 · Vue 3 / TypeScript"]
  vue --> api["FastAPI"]
  web --> api
  api --> resume["简历解析、ATS、历史版本"]
  api --> jobs["实习筛选与校招匹配"]
  api --> tracking["投递、邮箱和日程"]
  jobs --> db[("PostgreSQL")]
  resume --> db
  tracking --> db
  sources["JobRadar 与原有采集渠道"] --> jobs
  resume --> model["DeepSeek"]
  jobs --> model
```

## 从页面找到对应代码

| 修改目标 | 页面入口 | 后端或桌面入口 |
| --- | --- | --- |
| 实习列表、筛选和城市范围 | [工作台脚本](../frontend/workbench/app.js) | [地区](../backend/packages/internships/regions.py)、[实习接口](../backend/apps/api/main.py) |
| 按不同简历匹配岗位 | [工作台脚本](../frontend/workbench/app.js) | [简历与实习接口](../backend/apps/api/resume_assistant.py)、[匹配计算](../backend/packages/internships/resume_match.py) |
| 简历历史版本 | [ResumeVersions.vue](../frontend/resume/src/components/ResumeVersions.vue) | [版本管理](../backend/apps/api/resume_assistant.py) |
| ATS 评分 | [AtsPanel.vue](../frontend/resume/src/components/AtsPanel.vue) | [检测规则](../backend/apps/api/ats_report.py) |
| 模型与岗位范围配置 | [配置页面](../frontend/workbench/configuration.js) | [配置接口](../backend/apps/api/configuration.py) |
| 校招评分和岗位采集 | [主工作台](../frontend/workbench/) | [匹配](../backend/packages/matching/)、[采集流程](../backend/packages/pipeline/) |
| 实习每日更新 | [刷新入口](../frontend/workbench/app.js) | [调度脚本](../backend/scripts/national_internships.py)、[桌面进程管理](../backend/packages/desktop_runtime/supervisor.py) |
| 桌面窗口与浏览器 | [桌面渲染层](../desktop/renderer/) | [主进程](../desktop/src/main.ts)、[浏览器适配](../desktop/browser/) |

## 哪些变动需要一起检查

- 修改简历展示时，改动通常集中在 Vue 组件。接口字段变化还需要检查 [API 客户端](../frontend/resume/src/api/client.ts) 和后端响应结构。
- 实习与秋招分别保存岗位范围。实习搜索会读取简历版本，修改简历删除、切换或保存逻辑后，应验证实习查询与秋招选择是否仍然正确。
- 主工作台在同源的 `/resume-studio/` 页面中加载简历前端。两者通过消息协调显示、页面高度和跳转。调整嵌入方式时保留来源校验。
- 数据模型发生变化时，在 [迁移目录](../backend/migrations/) 添加新编号。旧 SQL 的内容与换行参与校验，不要重写已发布的迁移。

## 代码来源

基础工作台沿用 [RecruitOps v0.1.7](https://github.com/849879772/recruitops-agent)。JobOrbit 扩展了实习工作台、简历优化与版本管理、ATS 检测和分板块配置，接入 [JobRadar](https://github.com/lijiaqi-AI-Product-Manager/job_radar) 实习索引。上游许可见 [LICENSE](../LICENSE)，城市数据许可见 [离线数据目录](../backend/packages/internships/data/)，浏览器和填表适配器的说明随源码保留。
