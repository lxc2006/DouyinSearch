# DouyinSearch V1.0

Windows 桌面端的抖音视频检索与人工核查工具。输入多个关键词或话题，浏览网页提供的候选视频，再用发布时间、时长、点赞和标签缩小范围。话题以带 # 的关键词提交到视频搜索页。结果取决于当前网页和登录状态。

## 运行

需要 Windows 11、Python 3.12 和 Microsoft Edge。在 PowerShell 中执行：

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m douyinsearch
~~~

已在工作区创建 .venv 时，可直接执行最后一行。Playwright 使用系统安装的 Microsoft Edge。

1. 如果网页要求登录，点击「登录抖音」，在 Edge 完成登录后关闭登录窗口。
2. 输入关键词或话题，在数据访问获准的范围内开始搜索。「采集参数」中的平台排序按网页实际显示的选项更新。首次使用网页默认顺序。
3. 修改条件后可点击「重新筛选」，排序和筛选作用于整批结果。使用「从本地 MP4 取时长」可填入时长上下 5 秒的区间。
4. 点击封面中央播放按钮，在竖屏播放器内直接播放视频。浏览器未提供可播放链接的卡片会显示「暂无预览」。核查后使用「标为已核查」，也可通过卡片打开原页。

搜索遇到安全验证时，在 Edge 中手动完成验证。等待期间暂停采集和任务倒计时。网页恢复搜索结果后，程序继续本次任务。关闭仍在验证的网页时，程序会显示验证失败。

默认每页 12 张竖屏卡片，列数随结果区宽度自动调整。标题和简介默认显示两行，较长时可以展开全文。关键词和标签匹配支持分别选择 AND / OR。小时筛选以任务发起时的北京时间为基准。任务开始后的筛选修改作用于界面结果，采集的有效数量上限按任务启动时的条件判断。

设置、核查状态与 Edge 登录配置保存在当前用户的 %LOCALAPPDATA%\DouyinSearch。SQLite 中保存作品标识与核查时间。候选视频元数据保存在当前应用进程。

## 数据源探针

在获准访问的环境中，关闭桌面端的采集或登录窗口后运行探针。命令会记录每批读取量、重复数、网页排序和过滤能力，以及候选字段的覆盖和精度。

~~~powershell
.\.venv\Scripts\python.exe -m douyinsearch.probe --keywords "国外搞笑，抽象视频" --topics "国外整活" --pages 2 --limit 20 --report authorized-source-report.md
~~~

可通过 --recent-hours、--min-seconds、--max-seconds 和 --sort 核查原生控件和排序。当前调研与验证状态见 [DATA_SOURCE_REPORT.md](DATA_SOURCE_REPORT.md)。

## Windows 打包

~~~powershell
.\.venv\Scripts\python.exe -m pip install -e ".[package]"
.\.venv\Scripts\python.exe -m PyInstaller --onedir --windowed --name DouyinSearch --paths . --collect-data tzdata --collect-data douyinsearch douyinsearch\__main__.py
~~~

程序位于 dist\DouyinSearch\DouyinSearch.exe。移动或分发时保留整个 DouyinSearch 目录。搜索和登录需要当地已安装的 Microsoft Edge。

## 界面依据

- 浅色界面使用 Material 3 的 Surface、Surface Container 和 Primary 色彩角色，区分背景、参数面板、卡片和主按钮的视觉层级。[Material 3 色彩角色](https://m3.material.io/styles/color/the-color-system/)
- 控件采用圆角描边输入框、填充主按钮、色调次按钮及键盘焦点反馈。标题、正文和标签按 Material 3 字体层级设置，使用随附的 Roboto 与 Noto Sans SC。[Material 3 桌面组件](https://m3.material.io/foundations/desktop/components) · [Material 3 字体](https://m3.material.io/styles/typography/overview/) · [Roboto 字体许可证](douyinsearch/assets/Roboto-OFL.txt) · [Noto Sans SC 字体许可证](douyinsearch/assets/NotoSansSC-OFL.txt)
- 顶栏与蓝色强调色参考 Chrome 的 Material You 设计。可浏览的视频卡片采用 Chrome 网上应用店的标题层级、柔和卡片底色和清晰图标。[Chrome 桌面设计](https://blog.google/products-and-platforms/products/chrome/google-chrome-new-features-redesign-2023/) · [Chrome 网上应用店设计](https://blog.google/products-and-platforms/products/chrome/google-chrome-web-store-redesign/)
