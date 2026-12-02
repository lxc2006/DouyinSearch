# DouyinSearch V1.0 数据源报告

## 2026-12-02 调研

数据源实现以 Microsoft Edge 打开抖音的普通网页视频搜索。它读取正常渲染的结果卡片、作品链接和可见筛选控件，并按作品 ID 匹配浏览器正常搜索响应提供的媒体地址。网页要求登录时，用户可通过软件入口在 Edge 内正常登录。遇到限频或访问拒绝时，搜索任务结束并显示原因。出现安全验证时暂停采集与任务倒计时，由用户在 Edge 中手动完成验证。

调研工具打开抖音视频搜索地址时未取得网页内容。本次未获得获准用于自动化采集和预览的线上样本，实时结果数量、字段覆盖率、登录要求、排序及软件内播放情况仍待探针核查。抖音用户服务协议第 5.1 和 5.3 节约束自动化采集和站外使用。开放平台的视频搜索仅适用于申请通过的相关关键词，并返回最近一天的公开视频。[抖音用户服务协议](https://www.douyin.com/draft/douyin_agreement/douyin_agreement_user.html?id=6773906068725565448&ug_source=yd_tbbg) · [开放平台视频搜索管理](https://open.douyin.com/platform/resource/docs/ability/search-management/video/)

## 字段获取与精度

| 字段 | 网页来源与精度 | 授权线上实测 |
| --- | --- | --- |
| video_id | 作品链接或网页可见结果节点上的视频 ID | 待验证 |
| title、description | 卡片的标题或文案 | 待验证 |
| author_name、author_id | 卡片作者昵称与可见作者链接 | 待验证 |
| published_at | 页面时间标记。区分时间戳、分钟、日期和相对时间 | 待验证 |
| duration_seconds | 媒体元数据或卡片时码，统一为秒 | 待验证 |
| like_count、comment_count、share_count、favorite_count | 卡片显示的指标。保留万、亿、加号等近似值及精度 | 待验证 |
| hashtags | 话题链接和可见文案标签 | 待验证 |
| cover_url | 可见卡片中的图片或海报地址，以及正常搜索响应中与可见作品对应的封面 | 待验证 |
| permalink | 抖音作品原页链接 | 待验证 |
| preview_source | 可见视频元素或正常搜索响应中与可见作品对应的媒体地址 | 真实链接播放待验证 |
| collected_at、source_keywords | 采集时的北京时间和命中的查询，由程序记录 | 由程序生成 |

发布时间、时长、点赞等字段缺失时保留空值。小时级筛选默认要求精确时间戳，用户可选择保留精度不足的候选，再通过卡片提示识别。点赞近似值按估计数筛选并以「约」显示。

## 搜索与分页

| 能力 | 实现 | 授权线上实测 |
| --- | --- | --- |
| 关键词和话题 | 多个独立网页查询，话题用带 # 的关键词 | 待验证 |
| 视频类型 | 请求网页的视频搜索页并读取具有视频标识的结果 | 待验证 |
| 原生发布时间和时长 | 发现网页筛选控件时选用覆盖本地范围的粗筛区间 | 待验证 |
| 原生排序 | 依据网页控件名称发现综合、最新、点赞最多 | 待验证 |
| 网页分页 | 使用页面的加载更多入口或滚动，按新出现的可读作品记录批次 | 待验证 |
| 结果数量、跨查询重复与顺序 | 探针按批次记数量及重复数，使用精度足够的字段核对顺序 | 待验证 |
| 软件内预览 | Qt Multimedia 在竖屏窗口中直接播放媒体地址 | 授权链接有效性和编解码兼容性待验证 |

使用 [README.md](README.md) 中的探针命令即可生成现场报告。网页折叠或缺失字段及后续页面结构变化会影响获取数量。

## 本地集成验收

在 Windows 和 Python 3.12.13 上，Edge 读取了本地 HTML 样本。两个并发查询各返回 13 张卡片，累计读取 26 条并去重为 13 条。按最近 3 小时和 12 秒做本地筛选后保留 12 条。验收同时检查了原生控件发现、近似点赞标注、整批排序、默认 4 列 × 3 行分页、中文显示及 SQLite 核查状态。

竖屏改版的离线验收使用 13 条搜索样本。通过 HTML 视频元素和按作品 ID 匹配的搜索响应取得媒体地址，在 150% 缩放下显示六列竖屏卡片，并验证了两行折叠与展开全文。Qt Multimedia 从本地 HTTP 地址播放 9:16 H.264 MP4，播放器收到连续视频帧。

## 上游参考

- MediaCrawler 主分支的项目版本为 0.1.0，声明 Python 3.11 或更新版本。调研了抖音模块的单关键词流程、浏览器会话和分页约束。其非商业学习许可的适用范围较窄，本项目独立实现可见页面读取。[项目元数据](https://github.com/NanmiCoder/MediaCrawler/blob/main/pyproject.toml) · [许可证](https://github.com/NanmiCoder/MediaCrawler/blob/main/LICENSE)
- TikTokDownloader 当前发布版为 DouK-Downloader 5.8，声明 Python 3.12 或更新版本，采用 GPL-3.0。参考了作品元数据、媒体地址和本地存储的边界，本项目自行实现卡片、播放与核查。[发布页](https://github.com/JoeanAmier/TikTokDownloader/releases/tag/5.8) · [项目元数据](https://github.com/JoeanAmier/TikTokDownloader/blob/master/pyproject.toml) · [许可证](https://github.com/JoeanAmier/TikTokDownloader/blob/master/license)
