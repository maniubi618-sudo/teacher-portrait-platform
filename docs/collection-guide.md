# 全国与海南公开采集、治理与定时更新

本功能与个人画像分开运行。公开公报只作区域教育背景；政策、通知、报道和学习资源只作路径参考，不能代替授权教师的日志、问卷或培训完成证明。

## 实际结果与覆盖边界

2026年11月6日在本机通过Requests实时取得6份2023—2025年公报、2条教育部政策和8条研修平台公告。首轮版本共72个统计单元（2地区×3年度×3学段×4指标），63个数值、9个海南生师比缺项；不是72个有效数字。无效或未明示字段不填零。处理规则升级产生独立版本，历史仍保留，历史行数不能当作当前统计数量。

首轮每源最多30个详情页；登记入口及本次目录发现结果保存在任务报告中。不宣称覆盖网站全部分页或全部公开资源。首轮目录只发现主题相关HTML页面；v2增加部分PDF适配，具体范围见文末。

| ID | 官方来源 | 用途 |
|---|---|---|
| moe_statistics | [教育部公报栏目](https://www.moe.gov.cn/jyb_sjzl/sjzl_fztjgb/) | 全国2023—2025年度；从目录继续发现新年度 |
| hainan_statistics | [海南统计局公报栏目](https://stats.hainan.gov.cn/tjj/tjgb/) | 海南三个已登记年度公报；保存栏目发现及覆盖 |
| moe_policies | [教师数字素养标准通知](https://www.moe.gov.cn/srcsite/A16/s3342/202302/t20230214_1044634.html)、[数字化赋能教师发展行动](https://www.moe.gov.cn/srcsite/A10/s7034/202507/t20250704_1196586.html) | 首批政策；可在网页补充同域详情种子 |
| ncet_training | [全国教师网络研修平台公告](https://teta.ncet.edu.cn/neweduc/portal/dj/listBulletin.do) | 主题相关培训通知与学习参考 |
| hainan_education | [海南省教育厅](https://edu.hainan.gov.cn/edu/) | 规划核验403，不可用候选，默认关闭；不计成功来源 |

海南种子：[2023](https://stats.hainan.gov.cn/tjj/tjgb/fzgb/2023/202402/t20240220_3598617.html)、[2024](https://stats.hainan.gov.cn/tjj/tjgb/fzgb/2023_87039/202503/t20250313_3832017.html)、[2025](https://stats.hainan.gov.cn/tjj/tjgb/fzgb/2023_88252/202602/t20260226_4032927.html)。年度是统计归属期，不是网页发布日期。

## 运行方式

在项目根目录执行。升级已有环境时先备份SQLite及data/public_raw，再安装新增依赖、增量初始化：

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m backend.scripts.init_public_sources
~~~

初始化只新增缺少的表与来源，更新内置解析版本；不清空库、不覆盖管理员入口或周期、不生成个人行为。原init_db入口也会登记公开来源。已有正式表的字段修改仍需正式迁移，不能把create_all当作任意结构迁移工具。

三终端分别运行后端、前端、采集服务；start.bat已打开三个窗口：

~~~powershell
.\.venv\Scripts\python.exe -m backend.run
npm.cmd --prefix frontend run dev
.\.venv\Scripts\python.exe -m backend.scripts.collector_worker
~~~

后端和采集服务须读取同一份.env、同一数据库。网页发起任务不会直接等待外站请求，返回202并排队。只有全局管理员能管理来源、计划、任务和重试；校级管理员、教研员、教师及主管部门只能按范围查询公开结果。

单次采集（无常驻服务时直接处理；已有服务时保留队列，由现有实例处理）：

~~~powershell
.\.venv\Scripts\python.exe -m backend.scripts.collect_public --sources moe_statistics hainan_statistics moe_policies ncet_training --once
~~~

只提交一个来源：

~~~powershell
.\.venv\Scripts\python.exe -m backend.scripts.collect_public --sources hainan_statistics
~~~

命令行使用同一数据库中的全局管理员账号，默认admin，可传--username。仅演示初始化创建Demo@2026账号；无演示环境请先用create_user创建管理员。命令行输出排队不等于外站采集成功，最终以任务记录为准。

## 网页与定时计划

1. 数据管理 → 公开采集：勾选启用来源或点击单源“立即采集”；来源配置仅接受登记官方域名的HTTPS入口。关闭来源同时关闭其计划。
2. 定时计划：选择每日/每周、星期、小时与分钟，时区固定Asia/Shanghai；勾选启用并保存后生效。默认全部关闭，不自行安排周期。
3. 任务记录：显示排队、运行、部分成功、失败、无更新或中断，以及真实阶段、已处理数量、原文版本、逐页问题和目录发现错误。详情可查看访问说明。
4. 失败重试：只重新处理失败页、失败目录和中断前未完成页；原来成功页面排除。同源的手动、定时与重试任务互斥。
5. 公开资料：分类查阅与导出；区域页独立年度统计；路径页根据短板主题和授权教师上下文关联参考。

独立服务使用APScheduler 3.x每10秒检查数据库计划。计划和next_run_at保存在业务表，恢复后只合并补跑最近一次已到期任务，不逐次追赶长期停机积压。FileLock保证同一项目工作目录单实例；数据库唯一活动槽阻止同源重叠。停机时不执行，心跳超过90秒或正常退出即离线。离线时页面明确显示“等待启动服务”。

这是一台电脑上的单实例方案；不声称提供跨主机分布式锁或高可用。部署多主机时需替换为跨主机协调，不能复制多个采集目录后宣称单实例。

## 采集与处理规则

~~~mermaid
flowchart LR
    A[登记入口和目录发现] --> B[遵守robots的HTTP采集]
    B --> C[原始HTML及摘要留存]
    C --> D[学段定位/字段提取/单位转换]
    D --> E[口径问题与来源版本]
    E --> F[公开年度统计/分类资源]
    F --> G[独立筛选/参考链接/导出]
~~~

Requests明确User-Agent、5秒连接/20秒读取超时，同站至少2秒间隔，最多3次退避尝试，单页面最大8MB。robots拒绝或不能确认规则的错误会阻止采集；404视为未提供规则，返回HTML而非规则时在报告中标记。不会绕过验证码、403、登录或访问限制。

实测教育部部分HTTPS请求由站点重定向至同一登记主机的HTTP页面，因此允许公开页面的同域HTTP传输跳转，并在任务中记录实际URL与警告；入口身份仍用HTTPS。没有关闭TLS证书校验，没有携带个人登录信息；不跟随到任意主机。海南栏目使用meta refresh导航，最多跟随3次并重新校验域名和robots；同栏目年度iframe与年度导航最多检查12个目录页，保留原文及发现结果。

URL去除锚点与跟踪参数，保留公告id等业务参数。ETag/Last-Modified、规范正文/日期/附件摘要及解析版本判断更新；未变记“无更新”，规则升级和原文修订新增版本。版本包含原始HTML SHA256、文件位置、正文摘要、来源、采集任务、发布日期、成文/生成日期和证据。原网站标为“生成日期”时按原标签理解，不自动断言为签发日。日期冲突保留两种来源并产生问题，不从URL猜测发布日期。

统计按小学、初中、普通高中定位。只取明确“专任教师”，不拿博士学位教师代替。支持万/亿、中文日期、脚注及被HTML标签拆开的数字；原值、原单位、规范值和精度说明并存。生师比只引用明确X:1，不用学生数除教师数补缺。

政策不是课程，培训报道不是可报名通知。未知学时、费用、对象、日期、截止时间均为空。只有明确有效期才判断过期，未知日期不代表仍开放。外地/单位定向资料从海南教师适用参考中排除；上下文带teacher_id时也验证对象权限和年级学段，政策与参考不会写入个人培训表。

NCET详情使用PDF查看器。v2直接访问登记的官方PDF原件，文本层优先，扫描页用可选OCR；逐项保留页码证据和缺项。不使用第三方文档查看器，不从缺失字段推测资格与认定学时。

## 分层、追溯和版本

- 配置与运行：public_sources、collection_schedules、collection_runs、collector_runtime。
- 原始层：public_documents、public_document_versions，以及data/public_raw的HTML和目录快照。
- 标准层：public_education_statistics、public_resources，每条引用原文版本。
- 发布层：查询只取每份原文的当前版本，趋势聚合同口径年度；API携带来源、日期、摘要、规则版本与质量说明。

公开数据由source.public_version单独计数；不调用个人bump_data_version，不混入dws评价、使用日志、问卷或培训事实。实际校验教师表、工具/AI/问卷/培训事实、观测完整性及系统设置的行数和SHA256均未改变。原文HTML不纳入源码仓库；备份时须同时复制数据库和data/public_raw，单独复制数据库会失去离线原文文件。

## 测试和排错

~~~powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -q
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
# 已初始化演示账号并启动本地服务后，真实HTTP验收：
.\.venv\Scripts\python.exe -m backend.scripts.verify_public --demo
~~~

verify_public只适用于包含默认演示账号与首轮公开结果的本地演示库；会登录演示账号、查询接口、打开导出文件，并检查之前保留的个人数据快照。不会把离线单元测试样例写入演示库。报告data/samples/public-smoke-report.json不包含会话令牌。

| 现象 | 处理 |
|---|---|
| 一直排队 | 启动第三终端，核对.env和数据库，查看心跳 |
| 已有服务提示 | 单实例保护生效，查看现有窗口；新任务已保留队列 |
| 403/robots/超时 | 查看逐页或目录错误，保留历史数据，稍后重试；不绕过访问限制 |
| 解析失败或缺项 | 查看原文证据和规则版本；缺项不补零，改版后更新适配器 |
| PDF字段为空 | 检查附件状态、OCR依赖及原文字段是否明示；未知值不补造 |
| 原文变更后仍无更新 | 检查是否收到304；规则升级会跳过旧解析版本的条件请求并重新处理 |
| Windows找不到时区 | 重新安装requirements，已显式包含tzdata |
| 重启后显示中断 | 上次进程异常退出已恢复标记，可在任务记录重试失败和未完成页 |
| 离线无原文文件 | 从同一备份恢复数据库和data/public_raw |

Windows原生、PowerShell/批处理执行和MySQL 8实例仍未在当前macOS环境实测；新增表已生成MySQL DDL，不等于数据库运行验收。未适配附件、全站历史分页和外部教学平台的授权个人数据接入仍未完成。

## 补充采集 v2（2026-11-06）

本节更新首轮的“63值/9缺项、PDF仅链接”状态。当前结果以 [补充报告](public-enrichment-report.md) 和 `data/samples/enrichment-report.json` 为准。

新增 `hainan_yearbooks`（年鉴2册）、`smartedu_learning`（课程目录2门）、`moe_digital_indicators`（数字教育背景2篇）、`zenodo_research`（外部科研仓库1项），共9个登记来源，教育厅候选仍关闭。研究仓库不是政府统计机构。

- 海南2024年鉴的2023数据：PDF第398/399/400/402页。
- 海南2025年鉴的2024数据：PDF第444/445/446/449页。
- 只提取经过核对的教育表21-6、21-7、21-8、21-11，逐页校验表号与统计年度。年鉴名称2025不能当成统计年度2025。
- 2025年鉴为扫描PDF，约325MiB；流式下载上限512MiB，HTML仍为8MiB。OCR只处理登记教育页，不扫描整本544页。原生文本优先，扫描页可选RapidOCR，缓存按PDF SHA256绑定。
- `data/reviews/hainan-yearbook-2025.json` 保存19处学校数原图核对结果，绑定精确PDF摘要，换版后不会沿用。不将OCR未识别的数字填成零。
- 省级优先保留公报非空原值（含万单位精度），年鉴只填公报缺项，另外列出精确原值作为补充来源。18个市县按年鉴列示，不补造未单列三沙；市县内部编号以HN开头，不冒充行政区划代码。
- 公告PDF逐页提取对象、费用、明示总学时、成文日期和活动结束日期；每项保留页码/片段/方法。成文日期不替代网页发布日期，案例征集截止不替代报名截止。每次学时与可选课时不代替总学时。
- 官方课程目录按DOM结构提取，保留标题、章节、单节视频时长；视频秒数不是认定培训学时。不下载视频、不代登录。
- 外部问卷使用Zenodo公开HTML记录页与页面文件链接，遵守禁止API路径的robots规则；出版方MD5及本地SHA256双校验。只分析P题号，不采集姓名/原编号，不映射本地教师。公开文件含150条响应、2条附加汇总行，其中1条含7分；量表端点未明确，1—5只是本次质检假设，149条用于描述，1条隔离待作者确认。两份文件是同批响应不同整理，不叠加样本。

Windows安装可选OCR支持（未安装时扫描页显示待提取，主应用照常启动）：

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-ocr.txt
.\.venv\Scripts\python.exe -m backend.scripts.init_public_sources
.\.venv\Scripts\python.exe -m backend.scripts.collect_public --sources hainan_yearbooks smartedu_learning moe_digital_indicators zenodo_research --once
~~~

网络访问失败时显示真实错误并保留原件。本轮两个课程先前Requests HTTP200下载成功，之后采集客户端访问HTTP500；一条公告HTML重试连接失败。使用已下载原件重新治理时，任务标记`raw_replay`，版本标记`verified-original-replay`及原下载时间，不宣称再次HTTP成功。来源`archived`表示原件已处理，实时错误保留。

需要重放已核验原件，可使用以下工具；清单中的路径、URL、SHA256和原下载时间必须对应已留存原件，不能用伪造网页替代真实结果：

~~~powershell
.\.venv\Scripts\python.exe -m backend.scripts.process_downloaded_yearbooks --source hainan_yearbooks --manifest data\samples\yearbook-originals.json
~~~

回放清单、原件和 SQLite 数据库存放在本地。换电脑时可重新采集，也可一并转移原件和清单，更新文件路径并保持摘要不变。重放复用同一进程锁，执行前先停止常驻采集服务，完成后再启动。

2025年海南3个明示生师比和统一年鉴市县表仍待核查。2026年11月14日已补充市县公报明细，见[本轮覆盖报告](hainan-2025-public-coverage.md)。外部样本不能验证海南规律；Mendeley文件下载节点TLS失败未导入，不关闭证书校验。后续补充官方来源时须新增规则与测试。
