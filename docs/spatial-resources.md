# 本地地图与可选空间分析

默认不附带行政区边界，不生成假边界。区域页面自动使用热力矩阵和排名柱状图。地区维度代码与地图几何是不同数据，不根据名称绘制虚构地图。

## 配置地图

通过MAP_GEOJSON_PATH环境变量提供本地GeoJSON绝对路径。旁边提供同名加.meta.json的来源与授权说明：

~~~json
{"level":"province","source":"实际资源的权威来源URL或来源说明","license":"实际授权及使用条件"}
~~~

这里只展示元数据结构，未附带任何真实地图。需自行取得可用于毕业设计的合法边界资源，不要将示例字符串当作授权。

文件须为FeatureCollection，每个Feature含properties.name、properties.adcode及Polygon/MultiPolygon几何。层级须与当前区域视图一致；不匹配、结构错误、缺来源或授权说明、文件超过8MB时自动降级。前端仅加载后端验证过结构的本地资源，数据按adcode关联，不伪造不存在的区域得分。

## 邻接矩阵

SPATIAL_ADJACENCY_PATH指向本地JSON，结构为source、level、neighbors；neighbors是行政区编号到邻接编号数组的映射。该关系必须来自实际边界拓扑或经验证的理论邻接，不能根据排行次序或得分相近程度编造。

系统检查来源说明、层级、区域覆盖、对称、无自邻接、无孤立、连通；至少4个区域且每个区域5名四维完整教师，均值非恒定。安装可选依赖后，使用libpysal行标准化权重与esda Moran，999次置换，固定种子42。

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-optional.txt
~~~

可选依赖不在应用启动时导入；数据或依赖缺失返回unavailable与具体原因。当前没有真实地图/邻接资源，未在真实地理数据上验算Moran分支。semopy仅作为扩展依赖，因缺少理论模型与数据条件未实现SEM估计，不以规则推荐冒充路径系数。
