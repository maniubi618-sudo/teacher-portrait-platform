# API接口说明

基础地址 http://127.0.0.1:5000/api。除health和login外均需 Authorization: Bearer <登录令牌>。令牌8小时过期，退出后服务端立即撤销，数据库只保存摘要。

JSON成功结构：success=true、data=结果、error=null、meta=元信息。失败为success=false、data=null、error包含code/message，同时返回适当HTTP状态。

状态码：400字段或分析请求无效，401未登录/会话过期，403角色或操作越权，404对象不存在或超出范围，409教师编号重复，413文件过大，503数据库失败。统计模型无法计算属于可解释的业务结果，返回200且data.status=unavailable及reason，不返回虚假数值。

## 接口清单

| 方法 | 路径 | 能力与权限 |
|---|---|---|
| GET | /health | 数据库连接检查 |
| POST | /auth/login | username/password，返回token/user/expires_in |
| GET | /auth/me | 当前用户及绑定范围 |
| POST | /auth/logout | 撤销当前令牌 |
| GET | /filters | 当前权限可见的地区、学校、学科、阶段、年级 |
| GET | /teachers | 管理员/教研员/教师；分页与组合筛选 |
| POST | /teachers | 管理员，目标学校也须在权限内 |
| GET/PUT/DELETE | /teachers/{id} | 详情；管理员编辑/停用；保留历史 |
| GET | /dashboard | KPI、分布、区域、趋势、变化与有效分母 |
| GET | /portraits/{id} | 个人四维、同校匿名均值、群体、输入依据 |
| GET | /clusters | 权限内K-Means摘要，教师仅同校匿名模型及本人归属 |
| GET | /regions | level=province/city/district/school，含基尼、地图及Moran状态 |
| GET | /scenarios | 覆盖、使用次数、学科分布、桑基、词云、相关矩阵 |
| GET | /analysis/correlation | 成对Pearson、r/p/n与不可计算原因 |
| GET | /analysis/regression | 相邻月OLS、HC3、置信区间、诊断 |
| GET | /development-index | level同区域，另可teacher；主管部门禁止teacher |
| GET | /teachers/{id}/recommendations | 动态规则推荐，保留已有任务状态 |
| PATCH | /tasks/{id} | 教师本人或授权管理员；status/note |
| POST | /questionnaires | 教师本人或授权管理员；teacher_id/assessment_date/answers |
| GET/PUT | /settings | 登录用户查看，只有全局管理员可修改 |
| GET | /metadata/metrics | 公式、来源、降级和限制 |
| GET | /import-types | 管理员可用的数据来源 |
| POST | /imports | 管理员；multipart file/kind；只预览 |
| POST | /imports/{batch}/commit | 仅上传者确认入库，再次验证范围与重复 |
| GET | /templates/{kind} | 管理员，format=xlsx或csv |
| GET | /quality | 管理员，按权限过滤原始行及本人上传批次 |
| GET | /exports/{kind} | teachers/evaluations/paths/index/regions/quality |

## 筛选与分页

通用参数：province、city、district、region_id、school_id、subject_id、grade、stage、years_min、years_max、start_date、end_date。地区使用系统维度代码，学科和学校使用整数ID；时间接受YYYY-MM或YYYY-MM-DD，按起止整月归一，最多60个月。默认2026-05至2026-10。

教师列表另含search、page（默认1）、page_size（默认20，最多100）。研究员搜索教师编号，显示匿名名称；管理员可搜索编号或名称。空范围返回空列表/空统计，不回退到全库。

请求权限条件先于用户筛选。管理员限制到绑定学校或地区；未绑定管理员为全局。教研员和主管部门必须绑定辖区，无绑定则空范围；教师仅本人。同校匿名参照通过受控聚合服务提供，不开放他人行明细。主管部门禁止教师列表、个人画像、路径及教师级导出。

## 关键请求示例

新增教师：

~~~json
{"code":"NEW0001","name":"虚构样例教师","school_id":1,"subject_id":1,"grade":"7年级","teaching_years":3}
~~~

提交自评：

~~~json
{"teacher_id":1,"assessment_date":"2026-10-31","answers":[3,4,3,4,3,4,3,4]}
~~~

answers必须为8个1—5的整数，测评日期不能晚于中国时区今天；月份自动入时间维度。自评只改变Q。返回before/after供反馈比较；新日期超出筛选窗时应调整时间范围。

任务更新：

~~~json
{"status":"in_progress","note":"已完成第一节培训并记录课堂应用计划"}
~~~

状态仅pending/in_progress/completed，记录最长500字。可单独更新任务记录，不直接修改评价结果。

设置PUT需提交当前完整config中的weights、thresholds、monthly_usage_target、training_hours_target、recommendation_weights。权重非负且和为1，三个阈值严格递减，目标为有限正数。服务端忽略客户端version，自动增加版本。

导出支持format=xlsx/csv；paths需teacher_id；index支持level。返回二进制附件，XLSX包含“口径与来源”页，CSV为UTF-8 BOM。主管部门只允许授权汇总导出。导出结果与API使用相同权限和筛选，不接受任意SQL或文件路径。

## 公开采集与年度资料（独立口径）

以下路径仍加/api前缀。管理接口仅全局管理员可用；所有公开查询也需登录。数据JSON继续包含success/data/error/meta，错误使用400/401/403/404/409等状态。网页发起采集只返回202与队列状态，不伪装为完成。

| 方法 | 路径 | 内容 |
|---|---|---|
| GET | /collection/sources | 登记来源、可用状态、最近成功、规则版本、服务状态 |
| PATCH | /collection/sources/{id} | enabled、entry_urls、discovery_urls；仅登记官方主机HTTPS入口 |
| GET | /collection/schedules | 所有来源的持久化周期 |
| GET/PUT | /collection/schedules/{source_id} | enabled、frequency=daily/weekly、hour、minute、weekday=0..6（周一到周日）；固定北京时间 |
| GET/POST | /collection/runs | 列表page/page_size/source_id；POST接收source_ids数组，1—20个来源 |
| GET | /collection/runs/{id} | 当前阶段、计数、覆盖、逐页问题、原文/解析版本、目录快照、访问说明 |
| POST | /collection/runs/{id}/retry | 失败/部分成功/中断任务的失败和未完成页；已成功页排除 |
| GET | /collection/status | online、state、pid、heartbeat_at、timezone、message |
| GET | /public/statistics | region=CN/460000、year（默认2025）、education_stage=primary/junior/senior（默认junior） |
| GET | /public/resources | type、dimension=0..3、eligible=true、teacher_id（可选授权教师上下文）、page/page_size |
| GET | /public/exports/{kind} | kind=statistics/resources，format=xlsx/csv；同查询条件与权限，带来源与方法说明 |

定时保存例：

~~~json
{"enabled":false,"frequency":"weekly","hour":9,"minute":30,"weekday":0}
~~~

关闭时next_run_at为空；启用后返回UTC的ISO时间，前端统一显示北京时间。离线可保存和排队，但不会自动启动独立服务。

任务状态：queued、running、succeeded、partial、failed、no_updates、interrupted。report中discovered为详情发现数、processed为实际处理数，new/updated/unchanged/failed为处理结果；quality_issues为缺项、日期冲突、PDF待提取等条目数，不等于失败页面数。coverage明确每源30详情上限及目录覆盖；discovery_snapshots包含目录原文摘要、保存位置和发现链接。重试只重试失败部分，并通过唯一活动槽复用同源在途任务。

年度统计items含metric、metric_name、value（允许null）、unit、raw_value、raw_unit、evidence、note。trend为同地区/学段的各年度值；没有数据时返回空趋势及明确缺项，不输出虚构零值。响应同时给出当前账号允许的regions、years、stages。学校/学科/教龄/个人月份参数不参与公开年度统计。

统计和资源关联source/source_id/url/title/version_id/parser_version、publication_date、document_date、collected_at、checked_at、content_hash、raw_hash、issues、attachments等追溯字段。资源额外返回extraction_scope、listing_url、适用对象、地区、主题、能力维度、有效期与限制；已适配PDF公告返回pdf_artifacts、field_evidence（页码/原文/方法）、duration_options及activity_end；尚未取得的字段保持为空。课程返回learning_units及video_seconds，后者不等于认定学时。

公开查询按账号辖区限制地区；CN始终可见，海南辖区用户另可见海南。全局管理员目录可看到外地定向，但eligible参考会排除外地/单位定向、过期及历史培训报道；teacher_id按既有对象权限验证，并排除明确不适用的年级/学科。未知对象与有效期仍须核验原文，不表示保证可报名。主管部门不能借teacher_id读取个人上下文。

公开资料不写入个人事实、不更改个人评价配置或数据版本。公开source.public_version单独递增。附件提取状态以pdf_artifacts.state为准；原始层重放标记acquisition_mode=verified-original-replay，不能当作实时HTTP成功。详细运行与故障处理见collection-guide.md。

### 公开数据补充接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | /public/digital-indicators | 保留地区、时期、限定词及单位的数字教育背景；可选year筛选，累计口径不可直接组成年度趋势 |
| GET | /public/research-datasets | 外部样本元数据、许可、署名、质检、原题号均值/标准差/分布、5条预览；不关联本地教师 |
| GET | /public/exports/digital | 指标、来源、证据及说明，XLSX/CSV |
| GET | /public/exports/research | 当前外部科研样本、对象、来源和许可署名，含假设范围质检说明 |

/public/statistics增加海南18个年鉴原列市县的region选项（HN开头为内部编号）；返回available_years、regional_comparison、逐字段alternative_sources。市县范围权限跟随海南授权，其他省份账户只可看全国，不通过编号越权。市县公报提供已核实的原文值。未明示值及待核实的规范值返回null。市县年鉴优先，公报原值保存在逐字段备选来源中。

/public/statistics 新增可选参数 `county_metric`，默认为 `teachers`，支持 `schools`、`teachers`、`students`、`student_teacher_ratio`。响应的 `county_details` 给出所选指标的18行明细，`coverage.metric_counts` 汇总该年与学段各指标的非空市县数。 `county_ranking.items` 仅从一个版本齐备的年鉴取数。字段返回 `source_type`、`statistic_status`、`statistic_status_evidence`、`evidence_url`。口径不同或待核查时保留原值，规范值为空。

`/public/exports/statistics` 可传 `scope=counties` 导出上述明细，否则导出所选地区四项指标。两种导出均支持CSV与XLSX。 `/public/resources` 增加 `type=learning_portal`，用 `reference_url` 提供平台入口。

所有新增查询和导出仍需登录。研究样本允许各登录角色读取，因为属于独立开放许可资料，不包含本地个人信息。公开资源导出新增成文日期、总学时、可选课时、费用、目录节数/视频秒数、活动结束、附件来源。
