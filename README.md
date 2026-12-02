# Python + ECharts 教师画像及提升路径可视化平台

可本地运行的本科毕业设计系统。Python 后端完成数据治理、指标计算和统计建模，Vue 前端通过 API 展示教师画像、区域差异、AI 场景、提升路径和综合发展指数。

**初始教师与个人业务数据全部为模拟演示数据**：500名虚构教师、24所虚构学校、4省8市16区县，观察期为2026年5—10月，种子42。权重、问卷、等级阈值与推荐收益为演示假设，不是经过实证验证的教育标准。地区名称真实，学校、教师和业务行为虚构。用户导入资料的来源仍需核验。

## 已实现功能

- 四种角色与全库、单校、辖区、本人权限；密码scrypt哈希、八小时服务端会话、退出失效；权限覆盖API、明细、筛选、上传和导出。
- 九个中文页面与动态驾驶舱；地区、学校、学科、年级、教龄、阶段、月份全局筛选及图表下钻。
- 教师新增、编辑、停用、组合查询和分页；四维雷达、同校匿名比较、计算依据和实际K-Means画像。
- 原始、标准、汇总三层数据；原始脏数据留存、字段映射、类型校验、缺失保留、异常隔离、去重和质量报告。
- Python实际计算能力评价、K-Means、加权基尼、Pearson、带诊断的多元回归和熵权指数；保存分析快照。
- 场景覆盖、应用排行、学科—场景桑基图、词云、区域热力矩阵；发展指数矩形树图、权重与过程明细。
- 差异化规则推荐、三阶段任务与记录、在线8题自评、复测反馈。完成任务不自动加分。
- CSV/XLSX校验预览、确认入库、重复文件幂等；16份模板；教师、评价、区域、路径、指数、质量导出。
- 全局参数配置、模型状态与指标说明；明确样本量、缺失、模拟数据和方法局限。
- 全国与海南公开采集：官方年度公报、政策与培训公告，独立仓库、原文版本与证据、增量去重、失败重试、网页定时计划及独立采集服务。区域页提供年度公开统计，提升路径提供官方参考链接；不改变个人能力分数。

![驾驶舱实际运行截图](docs/screenshots/dashboard-1366.jpg)

## Windows 安装与启动

安装 **Python 3.11 64位**、**Node.js 22.22.2**。SQLite演示无需MySQL、Docker和外部AI服务。

在项目根目录打开PowerShell，无需激活虚拟环境：

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m backend.scripts.init_db --demo
.\.venv\Scripts\python.exe -m backend.scripts.create_templates
npm.cmd --prefix frontend ci
~~~

终端一启动后端：

~~~powershell
.\.venv\Scripts\python.exe -m backend.run
~~~

终端二启动前端：

~~~powershell
npm.cmd --prefix frontend run dev
~~~

终端三启动独立采集服务（定时计划默认关闭）：

~~~powershell
.\.venv\Scripts\python.exe -m backend.scripts.collector_worker
~~~

访问 **http://127.0.0.1:5173/**；后端健康接口为 http://127.0.0.1:5000/api/health。前端通过Vite代理访问API，图表资源不依赖CDN。

也可双击 setup.bat 安装初始化，再双击 start.bat 打开前端、后端、采集服务三个窗口。安装脚本仅在配置不存在时复制，不覆盖现有配置；安装失败会停止。关闭服务窗口或按Ctrl+C停止。

### 演示账号

以下账号仅由显式的 --demo 初始化创建。默认演示密码均为 **Demo@2026**；可在首次初始化前通过 DEMO_PASSWORD 环境变量修改。

| 账号 | 角色和范围 |
|---|---|
| admin | 全局管理员；所有演示数据与全局参数 |
| school_admin | 管理员；仅第1所学校 |
| researcher | 海南辖区教研员；教师名称匿名 |
| teacher | DEMO0001本人资料、任务、自评及同校匿名参照 |
| authority | 海南辖区汇总；禁止个人明细及教师级导出 |

## macOS / Linux

~~~bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cp .env.example .env
.venv/bin/python -m backend.scripts.init_db --demo
npm --prefix frontend ci
.venv/bin/python -m backend.run
~~~

另一个终端运行 `npm --prefix frontend run dev`。如需处理公开采集任务，再在独立终端运行 `.venv/bin/python -m backend.scripts.collector_worker`。

## 初始化、重算和重建

- python -m backend.scripts.init_db --demo：建表、设置、演示账号与数据；重复执行不会重复生成或覆盖用户维护记录。
- python -m backend.scripts.seed_demo --seed 42：单独生成；已有演示数据则跳过。比较不同种子时使用不同空库。
- python -m backend.scripts.process_data --username admin --start 2026-05 --end 2026-10：重算权限内评价、聚类与熵权快照；输入和版本不变则复用。
- python -m backend.scripts.create_templates：生成CSV/XLSX模板，已有模板不覆盖。
- python -m backend.scripts.reset_demo --confirm-reset-demo：仅重建不含用户维护教师的SQLite演示库，重建前备份；其他情况请使用新数据库。

默认数据库为 data/teacher_portrait.db，不纳入版本管理。--demo不使用报告中的个人信息。原始数据保留；缺失不补成零。预览不改变标准事实，确认后才入库。重复档案与日志跳过，不通过导入覆盖原记录；教师更新使用编辑功能。

### 导入约定

数据管理提供教师资料、四类工具日志、AI场景、问卷和培训模板，详见 [导入说明](docs/imports.md)。

标准日志采用教师—月份—来源月度粒度，API时间窗按整月归一。observed=true表示该来源该月完整；确认无活动才填0。四类工具来源全部完整后才计算频率，问卷与培训不相互替代。

## MySQL 8

创建MySQL 8.0.16及以上版本的专用数据库和账号：

~~~sql
CREATE DATABASE teacher_portrait CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
~~~

修改 .env 的 DATABASE_URL：

~~~text
mysql+pymysql://你的账号:URL编码后的密码@127.0.0.1:3306/teacher_portrait?charset=utf8mb4
~~~

执行相同初始化命令。SQLAlchemy使用同一套模型；生成的建表语句见 docs/schema.mysql.sql。可选 docker-compose.mysql.yml 使用MySQL 8镜像，启动前须设置 MYSQL_PASSWORD 和 MYSQL_ROOT_PASSWORD，SQLite无需启动它。

v1使用新库初始化；create_all不会迁移旧表。后续改字段应备份并编写迁移，或使用新数据库重建，不自动清空正式库。连接失败返回错误，不静默切换数据库。

无演示账号环境可交互创建账号：

~~~powershell
.\.venv\Scripts\python.exe -m backend.scripts.create_user --username manager --name 管理员 --role admin
~~~

密码交互输入并哈希保存；可用 --school、--region、--teacher 绑定范围。教研员/主管部门必须绑定地区，教师必须绑定已有教师。非演示初始化不自动导入地区、学校或账号。

## 测试与构建

~~~powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
~~~

测试使用独立内存数据库，不修改演示库。实际结果见 [测试报告](docs/test-report.md)。生产构建输出 frontend/dist；正式托管需静态服务器、前端路由回退至index.html及API反向代理，毕业演示直接使用Vite即可。

## 项目目录与文档

~~~text
backend/    应用工厂、API、权限、模型、服务、ETL、算法、collection采集流水线与测试
frontend/   Vue页面、ECharts组件、筛选状态、请求控制和前端测试
data/       本地SQLite、样例、CSV/XLSX模板
scripts/    PowerShell安装、启动和测试脚本
docs/       API、数据库、公式、导入、来源、答辩与测试说明
~~~

文档：[接口](docs/api.md) · [数据库与ER](docs/database.md) · [指标与算法](docs/algorithms.md) · [导入](docs/imports.md) · [来源与局限](docs/sources-and-limitations.md) · [答辩演示](docs/demo-guide.md) · [空间资源](docs/spatial-resources.md) · [公开采集与调度](docs/collection-guide.md)

## 常见问题与限制

- **地图/空间p值缺失**：默认没有已核验授权的边界与邻接矩阵，自动使用热力矩阵。可选空间分支未在真实地理数据上实测。
- **SEM未运行**：缺少经过论证的理论模型与真实样本，保留扩展依赖，使用规则推荐闭环，不伪造路径系数。
- **回归不可计算**：不足60名相邻月完整教师、变量常量或完全共线时返回原因；教师学校规模较小时属于预期状态。
- **分数为空**：检查时间和来源完整性；新教师或超出演示期可能没有记录，不能用零代替未知。
- **登录/数据库错误**：确认后端启动、--demo已初始化；修改DEMO_PASSWORD不覆盖已有账号密码。
- **端口占用**：关闭本项目已有服务；修改后端端口时同步修改Vite代理目标。
- **PowerShell阻止npm脚本**：使用 npm.cmd，不必更改系统执行策略。
- **下载依赖失败**：检查网络及包源后重试；安装尝试不等于测试成功。
- **未验证环境**：当前实测为macOS与SQLite；没有在Windows原生环境或MySQL 8实例上运行，不宣称已通过这些环境的验收。
- **研究局限**：模拟相关性、自评变化和推荐目标不能作为实际教育规律或已证实的教学改善效果。


## 公开数据采集与更新

仓库随附公开数据覆盖报告和核查快照。新检出时，运行初始化命令建立本地数据库，再按需采集公开来源。

已有数据库只需增量建表和登记来源，不重建教师资料：

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m backend.scripts.init_public_sources
.\.venv\Scripts\python.exe -m backend.scripts.collect_public --once
~~~

以全局管理员进入“数据管理 → 公开采集”，可选择来源执行；“定时计划”可自定义每日或每周的北京时间；“任务记录”显示真实阶段、页面计数与问题。**启用定时计划后须保持终端三运行**；停机期间不运行，重启后只合并补跑最近一次到期任务。单次命令在常驻服务已运行时只提交队列，不另启重复采集实例。

macOS/Linux对应命令为：

~~~bash
.venv/bin/python -m backend.scripts.init_public_sources
.venv/bin/python -m backend.scripts.collector_worker
# 另一终端提交；无常驻服务时可使用 --once 直接处理
.venv/bin/python -m backend.scripts.collect_public --sources moe_statistics hainan_statistics moe_policies ncet_training
~~~

“区域差异分析 → 教育年度统计”使用地区、年度、学段独立筛选。公开资料不是教师个人行为证据；已适配海南年鉴教育表与8份培训PDF，未知学时/费用/有效期保持为空，外地定向培训不列为海南教师适用参考。来源网站失败时保留上次成功内容与错误，不补造数值。

11月6日首轮补充23份公开文档：6份公报、2条政策、8条公告、2册年鉴、2门课程、2篇数字教育背景报道、1项科研数据。省级统计72单元中69个数值、3个缺项；另有18市县两年数据、79节课程目录、7项数字教育背景指标和149条外部问卷响应。课程与部分公告使用本轮已实际下载原件重处理，最新实时访问错误仍保留；详见[补充报告](docs/public-enrichment-report.md)。数据源覆盖及限制、第三进程启动、失败重试、数据库备份位置见 [采集指南](docs/collection-guide.md)。后续重新采集结果取决于官方站点当时的可访问情况。

可选扫描PDF识别：`python -m pip install -r backend/requirements-ocr.txt`；不安装时扫描页保留待提取。新增来源可单次运行 `python -m backend.scripts.collect_public --sources hainan_yearbooks smartedu_learning moe_digital_indicators zenodo_research --once`。年鉴首次下载约23MB与325MB，需等待真实进度。

数据入口：区域分析 → 教育年度统计（2024年可看市县与补充生师比）；数据管理 → 公开资料（学习资源目录、培训证据）；数据管理 → 科研开放样本（独立外部样本）。公开样本不代替海南或本校调查。

2026年11月14日补充海南2025年市县公报及教师AI研修资料。区域差异分析的教育年度统计页支持逐指标查看覆盖数、来源及CSV/XLSX明细。见[覆盖报告](docs/hainan-2025-public-coverage.md)。
