"""Video cards, asynchronous thumbnails, and the original-page player."""

from collections import OrderedDict
from datetime import datetime

from PySide6.QtCore import QObject, QRect, QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QColor, QPainter, QPainterPath, QPixmap, QTextLayout, QTextOption
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from douyinsearch.models import BEIJING, TimePrecision, Video, duration_text, relative_time, tag_name
from douyinsearch.theme import SURFACE, SURFACE_CONTAINER, button, label


def open_original(video: Video) -> None:
    if video.permalink:
        QDesktopServices.openUrl(QUrl(video.permalink))


def published_text(video: Video) -> str:
    if video.published_at is None:
        return "发布时间未知"
    when = video.published_at.astimezone(BEIJING)
    age = relative_time(when, datetime.now(BEIJING))
    if video.published_precision == TimePrecision.RELATIVE:
        return f"{video.published_label or age} · 相对时间"
    if video.published_precision == TimePrecision.DATE:
        return f"{when:%Y-%m-%d} · 约 {age}"
    if video.published_precision == TimePrecision.MINUTE:
        return f"{when:%Y-%m-%d %H:%M} · 约 {age}"
    return f"{when:%Y-%m-%d %H:%M:%S} · {age}"


def engagement_text(video: Video) -> str:
    like = "点赞未知"
    if video.like_count is not None:
        display = video.like_label if video.like_estimated else f"{video.like_count:,}"
        like = f"赞 {'约 ' if video.like_estimated else ''}{display}"
    if video.comment_count is None:
        return like
    comment = video.comment_label if video.comment_estimated else f"{video.comment_count:,}"
    return f"{like}  ·  评论 {'约 ' if video.comment_estimated else ''}{comment}"


class Covers(QObject):
    ready = Signal(str, QPixmap)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self.network = QNetworkAccessManager(self)
        self.cache: OrderedDict[str, QPixmap] = OrderedDict()
        self.in_flight: dict[str, QNetworkReply] = {}
        self.timeout_seconds = 30

    def request(self, url: str) -> QPixmap | None:
        if url in self.cache:
            self.cache.move_to_end(url)
            return self.cache[url]
        if url not in self.in_flight:
            request = QNetworkRequest(QUrl(url))
            request.setTransferTimeout(min(2_147_483_647, self.timeout_seconds * 1000))
            reply = self.network.get(request)
            self.in_flight[url] = reply
            reply.finished.connect(lambda: self.finish(url, reply))
        return None

    def finish(self, url: str, reply: QNetworkReply) -> None:
        thumbnail = QPixmap()
        if reply.error() == QNetworkReply.NetworkError.NoError and thumbnail.loadFromData(reply.readAll()):
            thumbnail = thumbnail.scaled(720, 720, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.in_flight.pop(url, None)
        self.cache[url] = thumbnail
        if len(self.cache) > 96:
            self.cache.popitem(last=False)
        reply.deleteLater()
        self.ready.emit(url, thumbnail)


class TextPreview(QLabel):
    def __init__(self, text: str, lines: int, role: str = "") -> None:
        super().__init__()
        self.full_text = " ".join(text.split())
        self.lines = lines
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAccessibleName(self.full_text)
        self.setToolTip(self.full_text)
        if role:
            self.setProperty("role", role)
        self.setWordWrap(False)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(20, self.fontMetrics().lineSpacing() * self.lines + 2)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        width = self.contentsRect().width()
        if width <= 0:
            return
        elide = Qt.TextElideMode.ElideRight
        if self.lines == 1:
            self.setText(self.fontMetrics().elidedText(self.full_text, elide, width))
            return
        text_layout = QTextLayout(self.full_text, self.font())
        options = QTextOption()
        options.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        text_layout.setTextOption(options)
        text_layout.beginLayout()
        first = text_layout.createLine()
        if first.isValid():
            first.setLineWidth(width)
            split = first.textLength()
        else:
            split = len(self.full_text)
        text_layout.endLayout()
        last_line = self.fontMetrics().elidedText(self.full_text[split:].lstrip(), elide, width)
        self.setText(self.full_text[:split].rstrip() + ("\n" + last_line if last_line else ""))


class CoverView(QWidget):
    play = Signal()

    def __init__(self, video: Video, reviewed: bool, covers: Covers) -> None:
        super().__init__()
        self.url = video.cover_url
        self.thumbnail = QPixmap()
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setMinimumHeight(124)
        frame = QGridLayout(self)
        frame.setContentsMargins(9, 9, 9, 9)
        frame.setRowStretch(1, 1)
        frame.setColumnStretch(1, 1)
        status = label("已核查" if reviewed else "待核查", "reviewed" if reviewed else "overlay")
        frame.addWidget(status, 0, 0, 1, 3, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        time = label(duration_text(video.duration_seconds), "overlay")
        frame.addWidget(time, 2, 0, 1, 3, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)
        play = button("", "play", "play")
        play.setFixedSize(44, 44)
        play.setIconSize(QSize(23, 23))
        play.setAccessibleName("预览视频")
        play.setToolTip("在软件内预览")
        play.setEnabled(bool(video.preview_source or video.permalink))
        play.clicked.connect(self.play)
        frame.addWidget(play, 1, 1, Qt.AlignmentFlag.AlignCenter)
        if self.url:
            covers.ready.connect(self.update_thumbnail)
            thumbnail = covers.request(self.url)
            if thumbnail is not None:
                self.thumbnail = thumbnail

    def heightForWidth(self, width: int) -> int:
        return max(124, round(width * 0.54))

    def sizeHint(self) -> QSize:
        return QSize(225, self.heightForWidth(225))

    def update_thumbnail(self, url: str, pixmap: QPixmap) -> None:
        if url == self.url:
            self.thumbnail = pixmap
            self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        boundary = QPainterPath()
        boundary.addRoundedRect(QRectF(self.rect()), 13, 13)
        painter.setClipPath(boundary)
        painter.fillRect(self.rect(), QColor(SURFACE_CONTAINER))
        if self.thumbnail.isNull():
            return
        fitting = self.thumbnail.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        target = QRect((self.width() - fitting.width()) // 2, (self.height() - fitting.height()) // 2, fitting.width(), fitting.height())
        painter.drawPixmap(target, self.thumbnail)


class VideoCard(QFrame):
    play = Signal(object)
    review = Signal(object)

    def __init__(self, video: Video, reviewed: bool, covers: Covers) -> None:
        super().__init__()
        self.setObjectName("videoCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumSize(130, 276)
        shell = QVBoxLayout(self)
        shell.setContentsMargins(5, 5, 5, 4)
        shell.setSpacing(0)
        cover = CoverView(video, reviewed, covers)
        cover.play.connect(lambda: self.play.emit(video))
        shell.addWidget(cover)
        details = QVBoxLayout()
        details.setContentsMargins(7, 7, 7, 2)
        details.setSpacing(3)
        shell.addLayout(details)
        title = TextPreview(video.title or video.description or "标题未知", 2, "label")
        if video.source_keywords:
            title.setToolTip(title.full_text + "\n来源关键词  " + "、".join(video.source_keywords))
        details.addWidget(title)
        details.addWidget(TextPreview(video.author_name or "作者未知", 1, "muted"))
        details.addWidget(TextPreview(published_text(video), 1, "caption" if video.exact_time else "warning"))
        details.addWidget(TextPreview(engagement_text(video), 1, "caption"))
        tags = "  ".join(f"#{tag_name(tag)}" for tag in video.hashtags[:3])
        tag_label = TextPreview(tags, 1, "tag")
        if video.hashtags:
            tag_label.setToolTip("  ".join(f"#{tag_name(tag)}" for tag in video.hashtags))
        details.addWidget(tag_label)
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(3)
        review = button("已核查" if reviewed else "标为已核查")
        review.setToolTip("取消已核查" if reviewed else "标为已核查")
        review.setEnabled(bool(video.identity))
        review.clicked.connect(lambda: self.review.emit(video))
        actions.addWidget(review)
        actions.addStretch()
        original = button("", "icon", "external")
        original.setAccessibleName("打开抖音原页")
        original.setToolTip("在默认浏览器中打开原页")
        original.setEnabled(bool(video.permalink))
        original.clicked.connect(lambda: open_original(video))
        actions.addWidget(original)
        details.addLayout(actions)


class Player(QDialog):
    review = Signal(object)

    def __init__(self, video: Video, reviewed: bool, parent: QWidget) -> None:
        super().__init__(parent)
        self.video = video
        self.setWindowTitle("视频预览 · DouyinSearch")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(960, 690)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.setSpacing(9)
        header = QHBoxLayout()
        information = QVBoxLayout()
        information.setSpacing(3)
        information.addWidget(TextPreview(video.title or video.description or "视频预览", 1, "subheading"))
        information.addWidget(TextPreview(published_text(video), 1, "caption"))
        header.addLayout(information, 1)
        self.review_button = button("", "tonal", "check")
        self.review_button.setEnabled(bool(video.identity))
        self.set_reviewed(reviewed)
        self.review_button.clicked.connect(lambda: self.review.emit(video))
        header.addWidget(self.review_button)
        original = button("打开原页", "outline", "external")
        original.setEnabled(bool(video.permalink))
        original.clicked.connect(lambda: open_original(video))
        header.addWidget(original)
        layout.addLayout(header)
        self.message = label("正在打开抖音作品页", "muted")
        layout.addWidget(self.message)
        self.web = QWebEngineView(self)
        self.web.page().setBackgroundColor(QColor(SURFACE))
        self.web.loadFinished.connect(self.loaded)
        self.web.renderProcessTerminated.connect(
            lambda *_: self.message.setText("播放器网页已关闭。可以打开抖音原页继续查看。")
        )
        layout.addWidget(self.web, 1)
        if url := video.preview_source or video.permalink:
            self.web.setUrl(QUrl(url))
        else:
            self.message.setText("这条视频没有可用的预览地址。")

    def set_reviewed(self, checked: bool) -> None:
        self.review_button.setText("取消已核查" if checked else "标为已核查")

    def loaded(self, ok: bool) -> None:
        self.message.setText("在作品页内使用播放控件" if ok else "作品页加载失败。可以打开抖音原页继续查看。")
