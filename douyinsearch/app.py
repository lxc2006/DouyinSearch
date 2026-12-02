"""PySide6 desktop application and its search worker."""

import asyncio
from dataclasses import replace
from datetime import datetime
import logging
from pathlib import Path
import sys
from time import monotonic

from PySide6.QtCore import QEvent, QObject, QSize, QThread, QTimer, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLayout, QMainWindow, QProgressBar,
    QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)
import yaml

from douyinsearch.form import SearchForm
from douyinsearch.media import MIN_CARD_WIDTH, Covers, Player, VideoCard
from douyinsearch.models import BEIJING, CollectionOptions, Filters, SortOrder, Video, select_videos
from douyinsearch.search import Control, SearchRequest, Snapshot, collect, login
from douyinsearch.storage import AppStorage, data_directory
from douyinsearch.theme import ComboBox, apply_theme, button, icon, label


log = logging.getLogger(__name__)
VERIFICATION_HINT = "请在 Edge 中手动完成抖音安全验证。关闭验证网页将结束本次任务。"


class BrowserWorker(QObject):
    snapshot = Signal(object)
    login_ready = Signal()
    finished = Signal(str)

    def __init__(self, profile: Path, request: SearchRequest | None, timeout: int) -> None:
        super().__init__()
        self.profile = profile
        self.request = request
        self.timeout = timeout
        self.control = Control()

    @Slot()
    def run(self) -> None:
        message = ""
        try:
            if self.request is not None:
                asyncio.run(collect(self.request, self.profile, self.control, self.snapshot.emit))
            else:
                asyncio.run(login(self.profile, self.timeout, self.control, self.login_ready.emit))
                message = "登录窗口已关闭。若已在网页完成登录，可以开始搜索。"
        except Exception as error:
            log.exception("Browser task failed")
            message = f"浏览器任务失败。{str(error).splitlines()[0]}"
        finally:
            self.finished.emit(message)


class MainWindow(QMainWindow):
    def __init__(self, directory: Path) -> None:
        super().__init__()
        self.setWindowTitle("DouyinSearch")
        self.setWindowIcon(icon("brand", size=32))
        self.setMinimumSize(1010, 620)
        area = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1600, area.width()), min(1000, area.height() - 38))
        self.storage = AppStorage(directory)
        self.reviewed = self.storage.reviewed()
        self.covers = Covers(self)
        self.reference = datetime.now(BEIJING)
        self.filters = Filters()
        self.snapshot = Snapshot()
        self.page = 0
        self.page_count = 1
        self.page_size = CollectionOptions().page_size
        self.valid_limit: int | None = None
        self.shown: tuple[tuple[Video, bool], ...] = ()
        self.cards: list[VideoCard] = []
        self.thread: QThread | None = None
        self.worker: BrowserWorker | None = None
        self.player: Player | None = None
        self.started = 0.0
        self.closing = False
        self.login_window_ready = False

        central = QWidget()
        central.setObjectName("workspace")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.make_toolbar())
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        self.progress.hide()
        root.addWidget(self.progress)
        work = QHBoxLayout()
        work.setContentsMargins(18, 14, 18, 12)
        work.setSpacing(20)
        work.addWidget(self.make_sidebar())
        work.addLayout(self.make_results(), 1)
        root.addLayout(work, 1)
        root.addWidget(self.make_footer())

        self.tick = QTimer(self)
        self.tick.setInterval(500)
        self.tick.timeout.connect(self.update_statistics)
        self.load_preferences()
        self.update_buttons()
        self.render_results()
        self.start_button.setDefault(False)
        self.form.keywords.setFocus()

    def make_toolbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("appBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(18, 9, 18, 9)
        layout.setSpacing(10)
        self.collapse = button("", "icon", "sidebar")
        self.collapse.setAccessibleName("折叠或展开搜索参数")
        self.collapse.setToolTip("折叠或展开搜索参数")
        self.collapse.clicked.connect(self.toggle_sidebar)
        layout.addWidget(self.collapse)
        logo = label("")
        logo.setPixmap(icon("brand", size=32).pixmap(32, 32))
        layout.addWidget(logo)
        layout.addWidget(label("DouyinSearch", "brand"))
        layout.addSpacing(4)
        self.task_status = label("就绪", "status")
        layout.addWidget(self.task_status)
        layout.addStretch()
        self.login_button = button("登录抖音", "outline")
        self.login_button.clicked.connect(self.login_clicked)
        layout.addWidget(self.login_button)
        settings = button("设置", "tonal", "filter")
        settings.clicked.connect(self.open_settings)
        layout.addWidget(settings)
        return bar

    def make_sidebar(self) -> QFrame:
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(328)
        layout = QVBoxLayout(self.sidebar)
        layout.setContentsMargins(11, 11, 11, 10)
        layout.setSpacing(8)
        self.form = SearchForm()
        self.form.reset_requested.connect(self.restore_defaults)
        self.form.message.connect(self.show_message)
        layout.addWidget(self.form, 1)
        self.start_button = button("开始搜索", "filled", "search")
        self.start_button.clicked.connect(self.start_search)
        layout.addWidget(self.start_button)
        controls = QHBoxLayout()
        controls.setSpacing(6)
        self.pause_button = button("暂停", "tonal", "pause")
        self.pause_button.clicked.connect(self.pause_search)
        self.cancel_button = button("取消任务", "outline", "stop")
        self.cancel_button.clicked.connect(self.cancel_search)
        controls.addWidget(self.pause_button, 1)
        controls.addWidget(self.cancel_button, 1)
        layout.addLayout(controls)
        return self.sidebar

    def make_results(self) -> QVBoxLayout:
        stack = QVBoxLayout()
        stack.setSpacing(10)
        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(label("搜索结果", "heading"))
        header.addStretch()
        self.unreviewed = QCheckBox("仅看未核查")
        self.unreviewed.toggled.connect(self.toggle_unreviewed)
        header.addWidget(self.unreviewed)
        self.order = ComboBox()
        self.order.addItems([str(order) for order in SortOrder])
        self.order.setCurrentText(SortOrder.ORIGINAL)
        self.order.setToolTip("对全部已采集且符合条件的视频排序")
        self.order.currentIndexChanged.connect(self.order_changed)
        ordering = label("本地排序", "muted")
        ordering.setBuddy(self.order)
        header.addWidget(ordering)
        self.order.setAccessibleName("本地排序")
        header.addWidget(self.order)
        stack.addLayout(header)
        actions = QHBoxLayout()
        actions.setSpacing(5)
        self.results_count = label("0 条候选视频", "muted")
        actions.addWidget(self.results_count)
        actions.addStretch()
        apply = button("重新筛选")
        apply.setToolTip("用当前本地筛选条件更新已有结果")
        apply.clicked.connect(self.apply_filters)
        actions.addWidget(apply)
        self.clear_button = button("清空结果")
        self.clear_button.clicked.connect(self.clear_results)
        actions.addWidget(self.clear_button)
        stack.addLayout(actions)

        self.results = QStackedWidget()
        self.empty = QFrame()
        self.empty.setObjectName("empty")
        empty_layout = QVBoxLayout(self.empty)
        empty_layout.setContentsMargins(20, 20, 20, 20)
        empty_layout.setSpacing(8)
        empty_layout.addStretch(2)
        empty_icon = QFrame()
        empty_icon.setObjectName("emptyIcon")
        empty_icon.setFixedSize(66, 66)
        icon_layout = QHBoxLayout(empty_icon)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        pic = label("")
        pic.setPixmap(icon("search", size=33).pixmap(33, 33))
        icon_layout.addWidget(pic, 0, Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(empty_icon, 0, Qt.AlignmentFlag.AlignHCenter)
        self.empty_title = label("等待搜索", "subheading")
        self.empty_hint = label("在左侧输入关键词或话题，开始搜索。", "muted")
        self.empty_hint.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.empty_hint.setWordWrap(True)
        self.empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(self.empty_title, 0, Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addWidget(self.empty_hint)
        empty_layout.addStretch(3)
        self.results.addWidget(self.empty)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        list_layout = QVBoxLayout(content)
        list_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        list_layout.setContentsMargins(0, 0, 5, 2)
        list_layout.setSpacing(0)
        self.grid = QGridLayout()
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(10)
        list_layout.addLayout(self.grid)
        list_layout.addStretch()
        self.scroll.setWidget(content)
        self.card_reflow = QTimer(self)
        self.card_reflow.setSingleShot(True)
        self.card_reflow.timeout.connect(self.arrange_cards)
        self.scroll.viewport().installEventFilter(self)
        self.results.addWidget(self.scroll)
        stack.addWidget(self.results, 1)
        pages = QHBoxLayout()
        pages.setSpacing(9)
        pages.addStretch()
        self.prev_button = button("上一页", "outline", "prev")
        self.next_button = button("下一页", "outline", "next")
        self.prev_button.clicked.connect(lambda: self.change_page(-1))
        self.next_button.clicked.connect(lambda: self.change_page(1))
        self.page_label = label("第 1 / 1 页", "muted")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_label.setMinimumWidth(80)
        pages.addWidget(self.prev_button)
        pages.addWidget(self.page_label)
        pages.addWidget(self.next_button)
        pages.addStretch()
        stack.addLayout(pages)
        return stack

    def make_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("footer")
        layout = QVBoxLayout(footer)
        layout.setContentsMargins(18, 7, 18, 7)
        layout.setSpacing(4)
        self.status_line = label("就绪", "muted")
        self.status_line.setWordWrap(True)
        layout.addWidget(self.status_line)
        self.metrics = label("", "caption")
        self.metrics.setWordWrap(True)
        layout.addWidget(self.metrics)
        return footer

    def show_message(self, text: str) -> None:
        self.status_line.setText(text)

    def toggle_sidebar(self) -> None:
        self.sidebar.setVisible(self.sidebar.isHidden())

    def open_settings(self) -> None:
        self.sidebar.show()
        self.form.reveal_advanced()

    def load_preferences(self) -> None:
        try:
            preferences = self.storage.load_preferences()
            self.form.load_preferences(preferences)
        except (OSError, yaml.YAMLError, TypeError) as error:
            self.form.load_preferences({})
            self.show_message(f"本地设置读取失败，已使用默认值。{error}")
            return
        self.order.setCurrentText(preferences.get("order", SortOrder.ORIGINAL))
        self.unreviewed.setChecked(preferences.get("unreviewed_only") is True)
        try:
            self.page_size, self.valid_limit = self.form.result_limits()
        except ValueError:
            pass

    def save_preferences(self) -> None:
        values = self.form.preferences()
        values.update(order=self.order.currentText(), unreviewed_only=self.unreviewed.isChecked())
        try:
            self.storage.save_preferences(values)
        except OSError as error:
            self.show_message(f"本地设置保存失败。{error}")

    def restore_defaults(self) -> None:
        self.form.load_preferences({})
        self.unreviewed.setChecked(False)
        self.order.setCurrentText(SortOrder.ORIGINAL)
        self.apply_filters()
        self.show_message("已恢复默认设置")

    def apply_filters(self) -> None:
        try:
            filters = self.form.filters(self.reference, self.unreviewed.isChecked())
            page_size, valid_limit = self.form.result_limits()
        except ValueError as error:
            self.show_message(str(error))
            return
        self.filters = filters
        self.page_size, self.valid_limit = page_size, valid_limit
        self.page = 0
        self.render_results()
        self.save_preferences()
        self.show_message("已筛选当前候选视频")

    def order_changed(self) -> None:
        self.page = 0
        self.render_results()

    def toggle_unreviewed(self, checked: bool) -> None:
        self.filters = replace(self.filters, unreviewed_only=checked)
        self.page = 0
        self.render_results()

    def clear_results(self) -> None:
        self.snapshot = Snapshot()
        self.page = 0
        self.render_results()
        self.update_buttons()
        self.show_message("已清空结果")

    def render_results(self) -> None:
        selected = select_videos(self.snapshot.videos, self.filters, self.reviewed, SortOrder(self.order.currentText()))
        self.valid_count = len(selected)
        selected = selected[:self.valid_limit]
        self.results_count.setText(f"{len(selected)} 条候选视频")
        self.page_count = max(1, (len(selected) + self.page_size - 1) // self.page_size)
        self.page = min(self.page, self.page_count - 1)
        self.page_label.setText(f"第 {self.page + 1} / {self.page_count} 页")
        self.prev_button.setEnabled(self.page > 0)
        self.next_button.setEnabled(self.page + 1 < self.page_count)
        first = self.page * self.page_size
        visible = tuple((video, video.identity in self.reviewed) for video in selected[first:first + self.page_size])
        cards_changed = self.shown != visible
        if cards_changed:
            self.shown = visible
            while self.grid.count():
                item = self.grid.takeAt(0)
                item.widget().hide()
                item.widget().deleteLater()
            self.cards.clear()
            for video, checked in visible:
                card = VideoCard(video, checked, self.covers)
                card.play.connect(self.preview)
                card.review.connect(self.review)
                self.cards.append(card)
        if visible:
            self.results.setCurrentWidget(self.scroll)
            if cards_changed:
                self.arrange_cards()
        else:
            if self.snapshot.videos:
                self.empty_title.setText("没有符合条件的视频")
                self.empty_hint.setText("调整本地筛选条件后，点击「重新筛选」。")
            elif self.snapshot.reason:
                self.empty_title.setText("暂未获得候选视频")
                self.empty_hint.setText(self.snapshot.reason)
            elif self.snapshot.awaiting_verification:
                self.empty_title.setText("等待完成安全验证")
                self.empty_hint.setText(VERIFICATION_HINT)
            elif self.worker is not None and self.worker.request is not None:
                self.empty_title.setText("正在等待搜索结果")
                self.empty_hint.setText("收到候选视频后会显示在这里。")
            else:
                self.empty_title.setText("等待搜索")
                self.empty_hint.setText("输入关键词或话题，开始搜索。")
            self.results.setCurrentWidget(self.empty)
        self.update_statistics()

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.Resize and watched is self.scroll.viewport():
            if event.size().width() != event.oldSize().width():
                self.card_reflow.start(0)
        return super().eventFilter(watched, event)

    def arrange_cards(self) -> None:
        if not self.cards:
            return
        margins = self.scroll.widget().layout().contentsMargins()
        available = (
            self.scroll.maximumViewportSize().width()
            - self.scroll.verticalScrollBar().sizeHint().width()
            - margins.left() - margins.right()
        )
        gap = self.grid.horizontalSpacing()
        columns = max(1, (available + gap) // (MIN_CARD_WIDTH + gap))
        width = max(MIN_CARD_WIDTH, (available - gap * (columns - 1)) // columns)
        while self.grid.count():
            self.grid.takeAt(0)
        for index, card in enumerate(self.cards):
            card.fit_width(width)
            row, col = divmod(index, columns)
            self.grid.addWidget(card, row, col, Qt.AlignmentFlag.AlignTop)

    def change_page(self, direction: int) -> None:
        self.page = max(0, min(self.page + direction, self.page_count - 1))
        self.render_results()
        self.scroll.verticalScrollBar().setValue(0)

    def update_statistics(self) -> None:
        elapsed = monotonic() - self.started if self.started else self.snapshot.elapsed
        unknown_time = sum(not video.exact_time for video in self.snapshot.videos)
        unknown_duration = sum(video.duration_seconds is None for video in self.snapshot.videos)
        metrics = (
            f"原始 {self.snapshot.raw}",
            f"去重 {len(self.snapshot.videos)}",
            f"符合 {self.valid_count}",
            f"时间未知或不精确 {unknown_time}",
            f"时长未知 {unknown_duration}",
            f"失败 {self.snapshot.failures}",
            f"完成查询 {self.snapshot.completed}",
            f"耗时 {elapsed:.1f} 秒",
        )
        self.metrics.setText("  ·  ".join(metrics))

    def update_buttons(self) -> None:
        busy = self.worker is not None
        searching = busy and self.worker.request is not None
        verifying = searching and self.snapshot.awaiting_verification
        paused = searching and self.worker.control.paused.is_set()
        stopping = busy and self.worker.control.cancelled.is_set()
        self.task_status.setText(
            "正在停止" if stopping else "等待验证" if verifying else "已暂停" if paused
            else "搜索中" if searching else "登录中" if busy else "就绪"
        )
        self.progress.setVisible(searching and not verifying and not paused and not stopping)
        self.start_button.setEnabled(not busy)
        self.pause_button.setEnabled(searching and not verifying and not stopping)
        self.pause_button.setText("继续" if paused else "暂停")
        self.pause_button.setIcon(icon("play" if paused else "pause"))
        self.cancel_button.setEnabled(searching and not stopping)
        self.login_button.setText("关闭登录窗口" if busy and not searching else "登录抖音")
        self.login_button.setEnabled(not busy or (not searching and self.login_window_ready and not stopping))
        self.clear_button.setEnabled(not searching and bool(self.snapshot.videos or self.snapshot.reason))

    def start_search(self) -> None:
        if self.thread is not None:
            return
        try:
            queries = self.form.queries()
            if not queries:
                raise ValueError("请输入至少一个关键词或话题。")
            reference = datetime.now(BEIJING)
            filters = self.form.filters(reference, self.unreviewed.isChecked())
            options = self.form.options()
        except ValueError as error:
            self.show_message(str(error))
            return
        self.reference = reference
        self.filters = filters
        self.page = 0
        self.snapshot = Snapshot()
        self.page_size, self.valid_limit = options.page_size, options.valid_limit
        self.covers.timeout_seconds = options.network_seconds
        self.started = monotonic()
        self.show_message(f"开始搜索，共 {len(queries)} 个关键词或话题")
        request = SearchRequest(queries, filters, options, set(self.reviewed), reference)
        self.start_worker(request, options.network_seconds)
        self.tick.start()
        self.render_results()
        self.save_preferences()

    def start_worker(self, request: SearchRequest | None, timeout: int) -> None:
        thread = QThread(self)
        worker = BrowserWorker(self.storage.browser_profile, request, timeout)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.snapshot.connect(self.receive_snapshot)
        worker.login_ready.connect(self.login_ready)
        worker.finished.connect(self.worker_finished)
        worker.finished.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self.thread_finished)
        thread.finished.connect(thread.deleteLater)
        self.thread = thread
        self.worker = worker
        self.update_buttons()
        thread.start()

    def pause_search(self) -> None:
        if self.worker is None:
            return
        pause = self.worker.control.paused
        if pause.is_set():
            pause.clear()
            self.show_message("继续搜索")
        else:
            pause.set()
            self.show_message("已暂停。已发出的请求结束后暂停采集。")
        self.update_buttons()

    def cancel_search(self) -> None:
        if self.worker is not None:
            self.worker.control.cancelled.set()
            self.show_message("正在取消任务")
            self.update_buttons()

    def login_clicked(self) -> None:
        if self.worker is not None:
            self.worker.control.cancelled.set()
            self.update_buttons()
            return
        self.login_window_ready = False
        try:
            timeout = self.form.options().network_seconds
        except ValueError:
            timeout = CollectionOptions().network_seconds
        self.show_message("正在打开 Microsoft Edge 登录窗口")
        self.start_worker(None, timeout)

    @Slot()
    def login_ready(self) -> None:
        self.login_window_ready = True
        self.show_message("请在 Edge 中正常登录抖音，完成后关闭登录窗口。")
        self.update_buttons()

    @Slot(object)
    def receive_snapshot(self, snapshot: Snapshot) -> None:
        was_verifying = self.snapshot.awaiting_verification
        self.snapshot = snapshot
        self.form.update_platform_sorts(snapshot.sorts)
        if snapshot.reason:
            message = snapshot.reason
            if snapshot.notices:
                message = f"{message} · {snapshot.notices[-1]}"
            self.show_message(message)
        elif snapshot.awaiting_verification:
            self.show_message(VERIFICATION_HINT)
        elif was_verifying:
            self.show_message("正在继续搜索")
        elif snapshot.notices:
            self.show_message(snapshot.notices[-1])
        self.update_buttons()
        self.render_results()

    @Slot(str)
    def worker_finished(self, message: str) -> None:
        if message:
            self.show_message(message)
        self.tick.stop()
        self.started = 0

    @Slot()
    def thread_finished(self) -> None:
        self.thread = None
        self.worker = None
        self.update_buttons()
        self.render_results()
        if self.closing:
            self.close()

    @Slot(object)
    def review(self, video: Video) -> None:
        if not video.identity:
            return
        checked = video.identity not in self.reviewed
        self.storage.set_reviewed(video.identity, checked)
        if checked:
            self.reviewed.add(video.identity)
        else:
            self.reviewed.discard(video.identity)
        if self.player is not None and self.player.video.identity == video.identity:
            self.player.set_reviewed(checked)
        self.render_results()

    @Slot(object)
    def preview(self, video: Video) -> None:
        if self.player is not None:
            self.player.close()
        player = Player(video, video.identity in self.reviewed, self)
        player.review.connect(self.review)
        player.destroyed.connect(lambda: self.forget_player(player))
        self.player = player
        player.show()

    def forget_player(self, player: Player) -> None:
        if self.player is player:
            self.player = None

    def closeEvent(self, event) -> None:
        if self.worker is not None:
            event.ignore()
            self.closing = True
            self.worker.control.cancelled.set()
            self.update_buttons()
            return
        self.save_preferences()
        super().closeEvent(event)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    app = QApplication(sys.argv)
    app.setApplicationName("DouyinSearch")
    app.setApplicationVersion("1.0.0")
    apply_theme(app)
    window = MainWindow(data_directory())
    window.show()
    return app.exec()
