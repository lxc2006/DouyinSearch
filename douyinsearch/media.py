"""Portrait video cards, asynchronous thumbnails, and native media playback."""

from collections import OrderedDict
from datetime import datetime

from PySide6.QtCore import QObject, QRect, QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QColor, QPainter, QPainterPath, QPixmap, QTextLayout, QTextOption
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QSlider, QVBoxLayout, QWidget

from douyinsearch.models import BEIJING, TimePrecision, Video, duration_text, relative_time, tag_name
from douyinsearch.theme import ON_PRIMARY, SURFACE_CONTAINER, button, icon, label


MIN_CARD_WIDTH = 176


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
    def __init__(self, text: str, role: str = "") -> None:
        super().__init__()
        self.full_text = " ".join(text.split())
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAccessibleName(self.full_text)
        self.setToolTip(self.full_text)
        if role:
            self.setProperty("role", role)
        self.setWordWrap(False)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(20, self.fontMetrics().height() + 2)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        width = self.contentsRect().width()
        if width > 0:
            self.setText(self.fontMetrics().elidedText(self.full_text, Qt.TextElideMode.ElideRight, width))


class CardDescription(QWidget):
    height_changed = Signal()

    def __init__(self, video: Video) -> None:
        super().__init__()
        title = (video.title or "").strip()
        description = (video.description or "").strip()
        self.full_text = "\n".join(dict.fromkeys(part for part in (title, description) if part)) or "标题未知"
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        self.summary = label(self.full_text, "label")
        self.summary.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.summary.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.summary.setWordWrap(True)
        tooltip = self.full_text
        if video.source_keywords:
            tooltip += "\n来源关键词  " + "、".join(video.source_keywords)
        self.summary.setToolTip(tooltip)
        layout.addWidget(self.summary)
        self.expand_button = button("展开", glyph="down")
        self.expand_button.setCheckable(True)
        self.expand_button.toggled.connect(self.update_text)
        self.expand_button.hide()
        layout.addWidget(self.expand_button, 0, Qt.AlignmentFlag.AlignLeft)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if event.oldSize().width() != event.size().width():
            self.update_text()

    def update_text(self) -> None:
        width = max(1, self.contentsRect().width() - 1)
        self.summary.ensurePolished()
        # QTextLayout positions are UTF-16 offsets, including for titles with emoji.
        text = self.full_text.replace("\n", "\u2028")
        encoded = text.encode("utf-16-le")
        text_layout = QTextLayout(text, self.summary.font())
        options = QTextOption()
        options.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        text_layout.setTextOption(options)
        lines = []
        text_layout.beginLayout()
        for _ in range(3):
            line = text_layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            start = line.textStart() * 2
            end = start + line.textLength() * 2
            lines.append(encoded[start:end].decode("utf-16-le").rstrip())
        text_layout.endLayout()
        overflow = len(lines) > 2
        expanded = self.expand_button.isChecked()
        if overflow and not expanded:
            metrics = self.summary.fontMetrics()
            last = metrics.elidedText(lines[1] + "…", Qt.TextElideMode.ElideRight, width)
            self.summary.setText(lines[0] + "\n" + last)
        else:
            self.summary.setText(self.full_text)
        self.summary.setFixedHeight(self.summary.heightForWidth(width) + 2)
        self.expand_button.setVisible(overflow)
        self.expand_button.setText("收起" if expanded else "展开")
        self.layout().invalidate()
        self.updateGeometry()
        self.height_changed.emit()


class CoverView(QWidget):
    play = Signal()

    def __init__(self, video: Video, reviewed: bool, covers: Covers) -> None:
        super().__init__()
        self.url = video.cover_url
        self.thumbnail = QPixmap()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        frame = QGridLayout(self)
        frame.setContentsMargins(9, 9, 9, 9)
        frame.setRowStretch(1, 1)
        frame.setColumnStretch(1, 1)
        status = label("已核查" if reviewed else "待核查", "reviewed" if reviewed else "overlay")
        frame.addWidget(status, 0, 0, 1, 3, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        time = label(duration_text(video.duration_seconds), "overlay")
        frame.addWidget(time, 2, 0, 1, 3, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)
        if video.playback_url:
            play = button("", "play", "play")
            play.setFixedSize(44, 44)
            play.setIconSize(QSize(23, 23))
            play.setAccessibleName("预览视频")
            play.setToolTip("在软件内预览")
            play.clicked.connect(self.play)
            frame.addWidget(play, 1, 1, Qt.AlignmentFlag.AlignCenter)
        else:
            unavailable = label("暂无预览", "overlay")
            unavailable.setToolTip("搜索结果未提供可播放的视频链接")
            frame.addWidget(unavailable, 1, 1, Qt.AlignmentFlag.AlignCenter)
        if self.url:
            covers.ready.connect(self.update_thumbnail)
            thumbnail = covers.request(self.url)
            if thumbnail is not None:
                self.thumbnail = thumbnail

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
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        shell = QVBoxLayout(self)
        shell.setContentsMargins(5, 5, 5, 4)
        shell.setSpacing(0)
        self.cover = CoverView(video, reviewed, covers)
        self.cover.play.connect(lambda: self.play.emit(video))
        shell.addWidget(self.cover)
        details = QVBoxLayout()
        details.setContentsMargins(7, 7, 7, 2)
        details.setSpacing(3)
        shell.addLayout(details)
        description = CardDescription(video)
        description.height_changed.connect(self.fit_height)
        details.addWidget(description)
        details.addWidget(TextPreview(video.author_name or "作者未知", "muted"))
        details.addWidget(TextPreview(published_text(video), "caption" if video.exact_time else "warning"))
        details.addWidget(TextPreview(engagement_text(video), "caption"))
        tags = "  ".join(f"#{tag_name(tag)}" for tag in video.hashtags[:3])
        tag_label = TextPreview(tags, "tag")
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

    def fit_width(self, width: int) -> None:
        self.ensurePolished()
        self.setFixedWidth(width)
        margins = self.layout().contentsMargins()
        cover_width = self.contentsRect().width() - margins.left() - margins.right()
        self.cover.setFixedHeight(round(cover_width * 16 / 9))
        self.fit_height()

    def fit_height(self) -> None:
        self.layout().invalidate()
        self.setFixedHeight(self.sizeHint().height())


class Player(QDialog):
    review = Signal(object)

    def __init__(self, video: Video, reviewed: bool, parent: QWidget) -> None:
        super().__init__(parent)
        self.video = video
        self.setWindowTitle("视频预览 · DouyinSearch")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMinimumSize(320, 480)
        height = min(880, max(480, parent.screen().availableGeometry().height() - 60))
        self.resize(max(320, round((height - 142) * 9 / 16) + 32), height)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.setSpacing(9)
        header = QHBoxLayout()
        information = QVBoxLayout()
        information.setSpacing(3)
        information.addWidget(TextPreview(video.title or video.description or "视频预览", "subheading"))
        information.addWidget(TextPreview(published_text(video), "caption"))
        header.addLayout(information, 1)
        self.review_button = button("", "tonal", "check")
        self.review_button.setEnabled(bool(video.identity))
        self.set_reviewed(reviewed)
        self.review_button.clicked.connect(lambda: self.review.emit(video))
        header.addWidget(self.review_button)
        layout.addLayout(header)
        self.viewer = QVideoWidget()
        self.viewer.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        layout.addWidget(self.viewer, 1)
        self.message = label("正在加载视频", "muted")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        controls = QHBoxLayout()
        self.play_button = button("播放", "filled", "play")
        self.play_button.clicked.connect(self.toggle_playback)
        controls.addWidget(self.play_button)
        self.timeline = QSlider(Qt.Orientation.Horizontal)
        self.timeline.setAccessibleName("播放进度")
        self.timeline.setRange(0, 0)
        self.timeline.setEnabled(False)
        controls.addWidget(self.timeline, 1)
        self.timestamp = label("00:00 / 00:00", "caption")
        controls.addWidget(self.timestamp)
        layout.addLayout(controls)

        self.media = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.media.setAudioOutput(self.audio)
        self.media.setVideoOutput(self.viewer)
        self.media.playbackStateChanged.connect(self.playback_changed)
        self.media.mediaStatusChanged.connect(self.media_status_changed)
        self.media.errorOccurred.connect(self.playback_error)
        self.media.positionChanged.connect(self.update_position)
        self.media.durationChanged.connect(self.update_duration)
        self.media.seekableChanged.connect(self.timeline.setEnabled)
        self.timeline.sliderMoved.connect(self.media.setPosition)
        if url := video.playback_url:
            self.media.setSource(QUrl(url))
            self.media.play()
        else:
            self.message.setText("搜索结果未提供可播放的视频链接。")
            self.play_button.setEnabled(False)

    def set_reviewed(self, checked: bool) -> None:
        self.review_button.setText("取消已核查" if checked else "标为已核查")

    def toggle_playback(self) -> None:
        if self.media.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media.pause()
        else:
            if self.media.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia:
                self.media.setPosition(0)
            self.media.play()

    def playback_changed(self, state: QMediaPlayer.PlaybackState) -> None:
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.play_button.setText("暂停" if playing else "播放")
        self.play_button.setIcon(icon("pause" if playing else "play", ON_PRIMARY))

    def media_status_changed(self, status: QMediaPlayer.MediaStatus) -> None:
        if status in (QMediaPlayer.MediaStatus.LoadingMedia, QMediaPlayer.MediaStatus.StalledMedia):
            self.message.setText("正在加载视频")
            self.message.show()
        elif status in (
            QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia, QMediaPlayer.MediaStatus.EndOfMedia,
        ):
            self.message.hide()

    def update_duration(self, duration: int) -> None:
        self.timeline.setMaximum(duration)
        self.update_position(self.media.position())

    def update_position(self, position: int) -> None:
        if not self.timeline.isSliderDown():
            self.timeline.setValue(position)
        self.timestamp.setText(f"{duration_text(position / 1000)} / {duration_text(self.media.duration() / 1000)}")

    def playback_error(self, _error, message: str) -> None:
        self.message.setText("无法播放此视频。" + (f" {message}" if message else ""))
        self.message.show()

    def closeEvent(self, event) -> None:
        self.media.stop()
        super().closeEvent(event)
