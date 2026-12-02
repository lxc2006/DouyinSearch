"""Editable search conditions and collection preferences."""

from datetime import datetime, timedelta
from math import ceil, floor, isfinite
from pathlib import Path

from PySide6.QtCore import QDateTime, QUrl, Qt, Signal
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDateTimeEdit, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QLineEdit, QPlainTextEdit, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from douyinsearch.models import BEIJING, CollectionOptions, Filters, duration_text, search_queries, terms
from douyinsearch.theme import ComboBox, button, icon, label


PRESETS = (
    ("不限时间", "any"),
    ("最近 1 小时", 1),
    ("最近 3 小时", 3),
    ("最近 6 小时", 6),
    ("最近 12 小时", 12),
    ("最近 24 小时", 24),
    ("最近 48 小时", 48),
    ("最近 7 天", 168),
    ("最近 N 小时", "hours"),
    ("最近 N 天", "days"),
    ("自定义时间范围", "range"),
)

DEFAULTS = CollectionOptions()
CAPTIONS = {
    "per_keyword": "单查询采集上限",
    "total": "全局采集上限",
    "pages": "单查询批次上限",
    "valid_limit": "有效结果上限",
    "network_seconds": "网络超时（秒）",
    "task_seconds": "任务时长（秒）",
    "retries": "网络重试次数",
    "concurrency": "并发查询数",
    "page_size": "每页卡片数",
}


def number(text: str, name: str, converter=int, minimum: int = 0, *, optional: bool = False):
    if not text.strip() and optional:
        return None
    try:
        value = converter(text.strip())
        if not isfinite(value) or value < minimum:
            raise ValueError
        return value
    except (ValueError, OverflowError):
        unit = "整数" if converter is int else "数字"
        raise ValueError(f"「{name}」需要填写大于或等于 {minimum} 的{unit}。") from None


def pair(left: QWidget, right: QWidget) -> QWidget:
    container = QWidget()
    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(left, 1)
    layout.addWidget(right, 1)
    return container


def add_field(layout, name: str, field: QWidget) -> None:
    caption = label(name, "label")
    caption.setBuddy(field)
    field.setAccessibleName(name)
    layout.addWidget(caption)
    layout.addWidget(field)


class Section(QFrame):
    def __init__(self, title: str, expanded: bool) -> None:
        super().__init__()
        self.setObjectName("section")
        shell = QVBoxLayout(self)
        shell.setContentsMargins(4, 4, 4, 4)
        shell.setSpacing(0)
        self.toggle = QToolButton()
        self.toggle.setText(title)
        self.toggle.setProperty("variant", "section")
        self.toggle.setCheckable(True)
        self.toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        shell.addWidget(self.toggle)
        self.content = QWidget()
        self.body = QVBoxLayout(self.content)
        self.body.setContentsMargins(8, 3, 8, 9)
        self.body.setSpacing(5)
        shell.addWidget(self.content)
        self.toggle.toggled.connect(self.set_expanded)
        self.toggle.setChecked(expanded)
        self.set_expanded(expanded)

    def set_expanded(self, expanded: bool) -> None:
        self.toggle.setIcon(icon("down" if expanded else "next"))
        self.content.setVisible(expanded)


class SearchForm(QScrollArea):
    reset_requested = Signal()
    message = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.inputs: dict[str, QWidget] = {}
        self.defaults: dict[str, str] = {}
        content = QWidget()
        panel = QVBoxLayout(content)
        panel.setContentsMargins(0, 0, 5, 5)
        panel.setSpacing(10)
        self.setWidget(content)

        queries = Section("搜索条件", True)
        panel.addWidget(queries)
        self.keywords = QPlainTextEdit()
        self.keywords.setPlaceholderText("换行或用逗号分隔多个关键词")
        self.keywords.setFixedHeight(66)
        self.inputs["keywords"] = self.keywords
        add_field(queries.body, "关键词", self.keywords)
        self.topics = self.line("topics", "#话题")
        add_field(queries.body, "话题", self.topics)

        filters = Section("本地筛选", True)
        panel.addWidget(filters)
        self.period = ComboBox()
        for title, value in PRESETS:
            self.period.addItem(title, value)
        self.inputs["period"] = self.period
        add_field(filters.body, "发布时间 · 北京时间", self.period)
        self.recent = self.line("recent", "输入 N")
        self.recent.setAccessibleName("最近 N 小时或天数")
        filters.body.addWidget(self.recent)
        self.custom = QWidget()
        custom_layout = QVBoxLayout(self.custom)
        custom_layout.setSpacing(4)
        custom_layout.setContentsMargins(0, 0, 0, 0)
        self.start_time = self.date_edit("start_time")
        self.end_time = self.date_edit("end_time")
        add_field(custom_layout, "开始时间", self.start_time)
        add_field(custom_layout, "结束时间", self.end_time)
        filters.body.addWidget(self.custom)
        self.keep_unknown = self.checkbox("keep_unknown", "保留时间未知或精度不足")
        filters.body.addWidget(self.keep_unknown)
        self.period.currentIndexChanged.connect(self.period_changed)
        self.period_changed()

        self.min_seconds = self.line("min_seconds", "最短")
        self.max_seconds = self.line("max_seconds", "最长")
        self.min_seconds.setAccessibleName("最短视频时长（秒）")
        self.max_seconds.setAccessibleName("最长视频时长（秒）")
        filters.body.addWidget(label("视频时长（秒）", "label"))
        filters.body.addWidget(pair(self.min_seconds, self.max_seconds))
        self.mp4_button = button("从本地 MP4 取时长", "tonal", "video")
        self.mp4_button.clicked.connect(self.choose_mp4)
        filters.body.addWidget(self.mp4_button)
        self.min_likes = self.line("min_likes", "最低")
        self.max_likes = self.line("max_likes", "最高")
        self.min_likes.setAccessibleName("最低点赞量")
        self.max_likes.setAccessibleName("最高点赞量")
        filters.body.addWidget(label("点赞量", "label"))
        filters.body.addWidget(pair(self.min_likes, self.max_likes))

        matching = Section("关键词与标签匹配", False)
        panel.addWidget(matching)
        for key, caption in (
            ("required_words", "必须包含关键词"), ("excluded_words", "排除关键词"),
            ("required_tags", "必须包含标签"), ("excluded_tags", "排除标签"),
        ):
            field = self.line(key, "以逗号分隔")
            add_field(matching.body, caption, field)
            if key.startswith("required"):
                mode = ComboBox()
                mode.addItems(["全部匹配（AND）", "任一匹配（OR）"])
                mode.setAccessibleName(f"{caption}的匹配方式")
                self.inputs[f"{key}_mode"] = mode
                matching.body.addWidget(mode)

        self.advanced = Section("采集参数", False)
        panel.addWidget(self.advanced)
        self.platform_sort = ComboBox()
        self.platform_sort.addItem(DEFAULTS.platform_sort)
        self.platform_sort.setToolTip("搜索后显示当前抖音网页提供的排序选项")
        add_field(self.advanced.body, "平台侧排序", self.platform_sort)
        stop = ComboBox()
        stop.addItems(["按原始采集数量停止", "按有效结果数量停止"])
        self.inputs["stop_mode"] = stop
        add_field(self.advanced.body, "停止模式", stop)
        options_box = QWidget()
        options = QGridLayout(options_box)
        options.setContentsMargins(0, 0, 0, 0)
        options.setHorizontalSpacing(8)
        options.setVerticalSpacing(5)
        for index, (name, caption) in enumerate(CAPTIONS.items()):
            default = getattr(DEFAULTS, name)
            field = self.line(name, "不限" if default is None else "", "" if default is None else str(default))
            row, col = divmod(index, 2)
            options.addWidget(label(caption, "label"), row * 2, col)
            options.addWidget(field, row * 2 + 1, col)
            field.setAccessibleName(caption)
        self.advanced.body.addWidget(options_box)
        reset = button("恢复默认设置")
        reset.clicked.connect(self.reset_requested)
        self.advanced.body.addWidget(reset)
        panel.addStretch()
        self._local_media = QMediaPlayer(self)
        self._local_media.durationChanged.connect(self.use_mp4_duration)
        self._local_media.errorOccurred.connect(self.mp4_error)
        self._mp4_path: Path | None = None

    def line(self, name: str, placeholder: str, default: str = "") -> QLineEdit:
        field = QLineEdit(default)
        field.setPlaceholderText(placeholder)
        field.setMinimumWidth(0)
        self.inputs[name] = field
        self.defaults[name] = default
        return field

    def checkbox(self, name: str, title: str) -> QCheckBox:
        checkbox = QCheckBox(title)
        self.inputs[name] = checkbox
        return checkbox

    def date_edit(self, name: str) -> QDateTimeEdit:
        edit = QDateTimeEdit()
        edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        edit.setCalendarPopup(True)
        self.inputs[name] = edit
        return edit

    def period_changed(self) -> None:
        value = self.period.currentData()
        self.recent.setVisible(value in ("days", "hours"))
        self.custom.setVisible(value == "range")

    def reveal_advanced(self) -> None:
        self.advanced.toggle.setChecked(True)
        self.ensureWidgetVisible(self.advanced.toggle, 10, 12)
        self.advanced.toggle.setFocus()

    def update_platform_sorts(self, sorts: tuple[str, ...]) -> None:
        current = self.platform_sort.currentText()
        if sorts == tuple(self.platform_sort.itemText(i) for i in range(self.platform_sort.count())):
            return
        self.platform_sort.clear()
        self.platform_sort.addItems(sorts)
        if current in sorts:
            self.platform_sort.setCurrentText(current)

    def queries(self) -> tuple[str, ...]:
        return search_queries(self.keywords.toPlainText(), self.topics.text())

    def filters(self, reference: datetime, unreviewed_only: bool) -> Filters:
        preset = self.period.currentData()
        start = end = None
        if preset == "range":
            start, end = (edit.dateTime().toPython().replace(tzinfo=BEIJING) for edit in (self.start_time, self.end_time))
            self.validate_range(start, end, "发布时间")
        elif preset != "any":
            try:
                if preset in ("days", "hours"):
                    amount = number(self.recent.text(), "最近 N", minimum=1)
                    span = timedelta(**{preset: amount})
                else:
                    span = timedelta(hours=preset)
                start, end = reference - span, reference
            except OverflowError:
                raise ValueError("发布时间范围超出可表示的日期。") from None
        min_seconds = number(self.min_seconds.text(), "最短时长", float, optional=True)
        max_seconds = number(self.max_seconds.text(), "最长时长", float, optional=True)
        min_likes = number(self.min_likes.text(), "最低点赞量", optional=True)
        max_likes = number(self.max_likes.text(), "最高点赞量", optional=True)
        self.validate_range(min_seconds, max_seconds, "时长")
        self.validate_range(min_likes, max_likes, "点赞量")
        return Filters(
            **{key: terms(self.inputs[key].text()) for key in (
                "required_words", "excluded_words", "required_tags", "excluded_tags"
            )},
            all_words=self.inputs["required_words_mode"].currentIndex() == 0,
            all_tags=self.inputs["required_tags_mode"].currentIndex() == 0,
            from_time=start,
            to_time=end,
            keep_unknown_time=self.keep_unknown.isChecked(),
            min_seconds=min_seconds,
            max_seconds=max_seconds,
            min_likes=min_likes,
            max_likes=max_likes,
            unreviewed_only=unreviewed_only,
        )

    @staticmethod
    def validate_range(lower, upper, name: str) -> None:
        if lower is not None and upper is not None and lower > upper:
            raise ValueError(f"「{name}」的起始值应小于或等于结束值。")

    def options(self) -> CollectionOptions:
        values = {
            name: number(
                self.inputs[name].text(), caption,
                minimum=0 if name == "retries" else 1, optional=name == "valid_limit",
            )
            for name, caption in CAPTIONS.items()
        }
        stop_on_valid = self.inputs["stop_mode"].currentIndex() == 1
        if stop_on_valid and values["valid_limit"] is None:
            raise ValueError("按有效结果数量停止时，请填写「有效结果上限」。")
        return CollectionOptions(**values, stop_on_valid=stop_on_valid, platform_sort=self.platform_sort.currentText())

    def result_limits(self) -> tuple[int, int | None]:
        page_size = number(self.inputs["page_size"].text(), CAPTIONS["page_size"], minimum=1)
        valid_limit = number(self.inputs["valid_limit"].text(), CAPTIONS["valid_limit"], minimum=1, optional=True)
        return page_size, valid_limit

    def preferences(self) -> dict:
        values = {}
        for key, field in self.inputs.items():
            if isinstance(field, QPlainTextEdit):
                values[key] = field.toPlainText()
            elif isinstance(field, QLineEdit):
                values[key] = field.text()
            elif isinstance(field, QComboBox):
                values[key] = field.currentIndex()
            elif isinstance(field, QDateTimeEdit):
                values[key] = field.dateTime().toString(Qt.DateFormat.ISODate)
            elif isinstance(field, QCheckBox):
                values[key] = field.isChecked()
        return values

    def load_preferences(self, values: dict) -> None:
        now = datetime.now(BEIJING).replace(tzinfo=None, microsecond=0)
        default_dates = {"start_time": now - timedelta(days=1), "end_time": now}
        for key, field in self.inputs.items():
            value = values.get(key)
            if isinstance(field, QPlainTextEdit):
                field.setPlainText(value or "")
            elif isinstance(field, QLineEdit):
                field.setText(str(value) if value is not None else self.defaults[key])
            elif isinstance(field, QComboBox):
                index = value if isinstance(value, int) and 0 <= value < field.count() else 0
                field.setCurrentIndex(index)
            elif isinstance(field, QDateTimeEdit):
                date_time = QDateTime.fromString(value, Qt.DateFormat.ISODate) if isinstance(value, str) else QDateTime()
                field.setDateTime(date_time if date_time.isValid() else QDateTime(default_dates[key]))
            elif isinstance(field, QCheckBox):
                field.setChecked(value is True)
        self.platform_sort.setCurrentText(DEFAULTS.platform_sort)
        self.period_changed()

    def choose_mp4(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择一个本地视频", "", "MP4 视频 (*.mp4)")
        if path:
            self._mp4_path = Path(path)
            self._local_media.setSource(QUrl.fromLocalFile(path))

    def use_mp4_duration(self, millis: int) -> None:
        if self._mp4_path is None or millis <= 0:
            return
        seconds = millis / 1000
        self.min_seconds.setText(str(max(0, floor(seconds - 5))))
        self.max_seconds.setText(str(ceil(seconds + 5)))
        self.message.emit(f"{self._mp4_path.name} · {duration_text(seconds)} · 已填入时长范围")
        self._mp4_path = None
        self._local_media.setSource(QUrl())

    def mp4_error(self, _error, text: str) -> None:
        if self._mp4_path is not None:
            self._mp4_path = None
            self.message.emit(f"无法读取本地 MP4 的时长。{text}")
