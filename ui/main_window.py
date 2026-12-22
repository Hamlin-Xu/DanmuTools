import os
import re
import sys
import time

from PyQt5.QtWidgets import (
    QWidget, QLabel, QLineEdit, QComboBox, QPushButton, QFileDialog, QMessageBox,
    QProgressBar, QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem,
    QApplication, QSplitter, QMainWindow, QStackedWidget, QFrame,
    QAction, QAbstractItemView, QShortcut, QSizePolicy, QCompleter,
    QStyledItemDelegate, QStyle,
)
from PyQt5.QtGui import (
    QIcon, QFont, QDesktopServices, QKeySequence, QPixmap, QPainter, QColor,
    QPen, QLinearGradient, QPainterPath, QFontMetrics, QPalette,
)
from PyQt5.QtCore import (
    Qt, QThread, pyqtSignal, QSettings, QUrl, QStandardPaths, QStringListModel,
    QSize, QRectF, QTimer, QPointF,
)

from core.iqiyi import IqiyiFetcher
from core.bilibili import BilibiliFetcher
from core.tencent import TencentFetcher
from core.youku import YoukuFetcher
from core.utils import save_as_bilibili_xml
from core.search import PLATFORM_LABELS, search as search_series
from core.version import __version__, APP_NAME, APP_TITLE, PROJECT_URL

from .theme import (
    PLATFORM_COLORS, PLATFORM_STYLES, STYLE_SHEET,
    BANNER_OK_STYLE, BANNER_ERR_STYLE,
)

PLATFORM_COMBO = ["自动检测", "爱奇艺", "腾讯视频", "哔哩哔哩", "优酷"]
PLATFORM_BY_LABEL = {
    "爱奇艺": "iqiyi",
    "腾讯视频": "tencent",
    "哔哩哔哩": "bilibili",
    "优酷": "youku",
}
ROLE_PLATFORM = Qt.UserRole + 1
ROLE_TITLE = Qt.UserRole + 2
ROLE_KIND = Qt.UserRole + 3
ROLE_YEAR = Qt.UserRole + 4
ROLE_EPISODES = Qt.UserRole + 5
ROLE_UPCOMING = Qt.UserRole + 6
ROLE_EP_INDEX = Qt.UserRole + 10
ROLE_EP_LABEL = Qt.UserRole + 11
ROLE_EP_TITLE = Qt.UserRole + 12

AUTO_CHECK_LIMIT = 50      # 分集数不超过该值时默认全选
CONFIRM_LIMIT = 300        # 一次下载超过该集数时先确认

# --------------------------------------------------------------------------- #
# 小图标（用 QPainter 绘制，避免引入额外的图标文件）
# --------------------------------------------------------------------------- #
def _paint_search_icon(painter, color="#5C6B67"):
    pen = QPen(QColor(color), 1.7)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawEllipse(QRectF(2.3, 2.3, 8.2, 8.2))
    painter.drawLine(9.4, 9.4, 13.4, 13.4)


def _search_icon(color="#5C6B67"):
    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    _paint_search_icon(painter, color)
    painter.end()
    return QIcon(pixmap)


def _record_icon(color="#98A2B3"):
    """文件/文件夹线性小图标"""
    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor(color), 1.4)
    pen.setJoinStyle(Qt.RoundJoin)
    pen.setCapStyle(Qt.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    path = QPainterPath()
    path.moveTo(2.5, 5.0)
    path.lineTo(2.5, 12.3)
    path.quadTo(2.5, 13.2, 3.4, 13.2)
    path.lineTo(12.6, 13.2)
    path.quadTo(13.5, 13.2, 13.5, 12.3)
    path.lineTo(13.5, 6.5)
    path.quadTo(13.5, 5.6, 12.6, 5.6)
    path.lineTo(7.6, 5.6)
    path.lineTo(6.4, 4.2)
    path.lineTo(3.4, 4.2)
    path.quadTo(2.5, 4.2, 2.5, 5.0)
    painter.drawPath(path)
    painter.end()
    return QIcon(pixmap)


def _dot_icon(color):
    pixmap = QPixmap(14, 14)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(color))
    painter.drawEllipse(QRectF(3, 3, 8, 8))
    painter.end()
    return QIcon(pixmap)


# --------------------------------------------------------------------------- #
# 通用视觉组件
# --------------------------------------------------------------------------- #
class BrandMark(QWidget):
    """品牌图标：鼠尾草绿渐变圆角方块 + 奶油白播放键 + 小陶土圆点"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(38, 38)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.scale(self.width() / 46.0, self.height() / 46.0)
        rect = QRectF(0.5, 0.5, 45.0, 45.0)
        gradient = QLinearGradient(0, 0, 46, 46)
        gradient.setColorAt(0.0, QColor("#6B9E9A"))
        gradient.setColorAt(1.0, QColor("#3E6F69"))
        path = QPainterPath()
        path.addRoundedRect(rect, 13, 13)
        painter.fillPath(path, gradient)
        # 顶部一点高光
        highlight = QPainterPath()
        highlight.addRoundedRect(QRectF(3.0, 2.2, 40.0, 15.0), 9, 9)
        painter.fillPath(highlight, QColor(255, 255, 255, 22))
        # 奶油白播放三角
        triangle = QPainterPath()
        triangle.moveTo(18.0, 13.5)
        triangle.lineTo(34.0, 23.0)
        triangle.lineTo(18.0, 32.5)
        triangle.closeSubpath()
        painter.fillPath(triangle, QColor("#FFFDF8"))
        # 右上角一颗小陶土圆点，和页面的植物/陶土点缀呼应
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#F0B995"))
        painter.drawEllipse(QRectF(32.8, 9.2, 5.0, 5.0))
        painter.end()


class CreamShell(QFrame):
    """奶油白圆角应用外壳，右上角绘制低透明度植物线稿（不拦截鼠标）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Shell")
        self.setAttribute(Qt.WA_StyledBackground, True)

    @staticmethod
    def _paint_leaf(painter, x, y, length, width, angle, fill, stroke):
        painter.save()
        painter.translate(x, y)
        painter.rotate(angle)
        path = QPainterPath()
        path.moveTo(0, 0)
        path.cubicTo(length * 0.30, -width * 0.55, length * 0.72, -width * 0.52,
                     length, 0)
        path.cubicTo(length * 0.72, width * 0.52, length * 0.30, width * 0.55, 0, 0)
        path.closeSubpath()
        painter.setPen(QPen(stroke, 1.0))
        painter.setBrush(fill)
        painter.drawPath(path)
        painter.setPen(QPen(stroke, 0.9))
        painter.drawLine(QPointF(length * 0.14, 0), QPointF(length * 0.88, 0))
        painter.restore()

    def paintEvent(self, event):
        super().paintEvent(event)
        w, h = self.width(), self.height()
        if w < 720 or h < 420:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(1, 1, w - 2, h - 2), 20, 20)
        painter.setClipPath(clip)

        # 放在标题区右侧的留白里，避开右侧版本/关于按钮与正文
        ox = float(w - 282)
        branch = QPainterPath()
        branch.moveTo(ox + 4, 44)
        branch.cubicTo(ox + 34, 36, ox + 70, 22, ox + 106, 12)
        pen = QPen(QColor(79, 138, 124, 68), 1.5)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(branch)

        leaf_fill = QColor(107, 158, 154, 28)
        leaf_stroke = QColor(79, 138, 124, 70)
        for x, y, length, width, angle in (
            (ox + 22, 39, 21, 10, -140),
            (ox + 44, 32, 23, 11, -34),
            (ox + 62, 26, 21, 10, -146),
            (ox + 82, 20, 19, 9, -30),
            (ox + 98, 15, 15, 8, -112),
        ):
            self._paint_leaf(painter, x, y, length, width, angle,
                             leaf_fill, leaf_stroke)

        # 陶土色小花作为唯一暖色点缀
        center = QPointF(ox + 108, 12)
        painter.setPen(QPen(QColor(213, 161, 117, 75), 1.0))
        painter.setBrush(QColor(213, 161, 117, 36))
        for angle in range(0, 360, 72):
            painter.save()
            painter.translate(center)
            painter.rotate(angle)
            painter.drawEllipse(QRectF(1.5, -3.0, 8.0, 6.0))
            painter.restore()
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(232, 176, 141, 100))
        painter.drawEllipse(center, 2.8, 2.8)
        painter.end()


class CardPanel(QFrame):
    """统一的白色圆角卡片 + 编号标题栏"""

    def __init__(self, step, title, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(14, 9, 14, 11)
        self.root.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(6)
        badge = QLabel(str(step))
        badge.setObjectName("StepBadge")
        badge.setFixedSize(20, 20)
        badge.setAlignment(Qt.AlignCenter)
        title_label = QLabel(title)
        title_label.setObjectName("CardTitle")
        self.hint_label = QLabel("")
        self.hint_label.setObjectName("Hint")
        self.hint_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.hint_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        header.addWidget(badge)
        header.addWidget(title_label)
        header.addSpacing(4)
        header.addWidget(self.hint_label, 1)
        self.root.addLayout(header)

        self.body = QVBoxLayout()
        self.body.setSpacing(6)
        self.root.addLayout(self.body, 1)


class StateGlyph(QWidget):
    """空状态 / 加载状态图标，带可旋转的加载环"""

    def __init__(self, mode="search", parent=None):
        super().__init__(parent)
        self.setFixedSize(48, 48)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.mode = mode
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.setInterval(70)
        self._timer.timeout.connect(self._tick)
        if mode == "loading":
            self._timer.start()

    def set_mode(self, mode):
        if mode == self.mode:
            return
        self.mode = mode
        if mode == "loading":
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _tick(self):
        self._angle = (self._angle + 30) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.scale(self.width() / 58.0, self.height() / 58.0)
        background = QColor("#F1EEE8")
        accent = QColor("#667571")
        if self.mode in ("search", "loading"):
            background = QColor("#E8FAF6")
            accent = QColor("#3E6F69")
        elif self.mode == "episodes":
            background = QColor("#F8FFD4")
            accent = QColor("#58652F")
        elif self.mode == "error":
            background = QColor("#FFF0ED")
            accent = QColor("#9A3C33")
        elif self.mode == "empty":
            background = QColor("#FFF1E6")
            accent = QColor("#9A5F37")
        painter.setPen(Qt.NoPen)
        painter.setBrush(background)
        painter.drawEllipse(QRectF(2, 2, 54, 54))

        if self.mode == "loading":
            ring = QPen(QColor("#C7E5DD"), 4.5)
            ring.setCapStyle(Qt.RoundCap)
            painter.setPen(ring)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(QRectF(17, 17, 24, 24))
            arc = QPen(accent, 5.0)
            arc.setCapStyle(Qt.RoundCap)
            painter.setPen(arc)
            painter.drawArc(QRectF(17, 17, 24, 24), int((90 - self._angle) * 16), int(250 * 16))
        elif self.mode == "error":
            pen = QPen(accent, 3.0)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawEllipse(QRectF(18, 18, 22, 22))
            painter.drawLine(29, 23.5, 29, 30.0)
            painter.drawPoint(29, 35)
        elif self.mode == "episodes":
            pen = QPen(accent, 2.3)
            pen.setJoinStyle(Qt.RoundJoin)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(QRectF(18, 17, 22, 24), 5, 5)
            for y in (24.0, 29.0, 34.0):
                painter.drawLine(23, y, 31 if y != 34.0 else 27, y)
        else:
            painter.save()
            painter.translate(13.0, 13.0)
            painter.scale(2.0, 2.0)
            _paint_search_icon(painter, accent.name())
            painter.restore()
        painter.end()


class StateView(QWidget):
    """带图标、说明与可选进度条的页面状态占位"""

    def __init__(self, title="", subtitle="", glyph="search", parent=None):
        super().__init__(parent)
        self.setObjectName("StateView")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumHeight(104)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignCenter)

        self.glyph = StateGlyph(glyph)
        self._idle_glyph = glyph if glyph != "loading" else "search"
        self.title_label = QLabel(title)
        self.title_label.setObjectName("StateTitle")
        self.title_label.setAlignment(Qt.AlignCenter)
        self.title_label.setWordWrap(True)
        self.sub_label = QLabel(subtitle)
        self.sub_label.setObjectName("StateSub")
        self.sub_label.setAlignment(Qt.AlignCenter)
        self.sub_label.setWordWrap(True)
        self.busy_bar = QProgressBar()
        self.busy_bar.setObjectName("BusyBar")
        self.busy_bar.setRange(0, 0)
        self.busy_bar.setTextVisible(False)
        self.busy_bar.setFixedSize(140, 4)
        self.busy_bar.setVisible(False)

        layout.addWidget(self.glyph, 0, Qt.AlignHCenter)
        layout.addWidget(self.title_label)
        layout.addWidget(self.sub_label)
        layout.addWidget(self.busy_bar, 0, Qt.AlignHCenter)

    def set_state(self, title=None, subtitle=None, glyph=None, busy=False):
        if title is not None:
            self.title_label.setText(title)
        if subtitle is not None:
            self.sub_label.setText(subtitle)
        if glyph:
            self._idle_glyph = glyph if glyph != "loading" else self._idle_glyph
        if busy:
            self.glyph.set_mode("loading")
        else:
            self.glyph.set_mode(glyph if glyph and glyph != "loading" else self._idle_glyph)
        self.busy_bar.setVisible(bool(busy))

    def stop_busy(self):
        """切换到列表等非占位内容后，停掉隐藏占位里的加载动画计时器"""
        self.busy_bar.setVisible(False)
        if self.glyph.mode == "loading":
            self.glyph.set_mode(self._idle_glyph)

    def setText(self, text):
        """兼容纯文本调用：首行作为标题，其余作为说明"""
        lines = [line.strip() for line in str(text).splitlines() if line.strip()]
        title = lines[0] if lines else ""
        subtitle = "\n".join(lines[1:]) if len(lines) > 1 else ""
        busy = title.startswith("正在")
        self.set_state(title=title, subtitle=subtitle,
                       glyph="loading" if busy else None, busy=busy)


# --------------------------------------------------------------------------- #
# 列表绘制与交互
# --------------------------------------------------------------------------- #
class ResultDelegate(QStyledItemDelegate):
    """搜索结果：平台徽标 + 标题 + 年份/类型/集数"""

    def __init__(self, parent=None):
        super().__init__(parent)
        base = parent.font() if parent is not None else QFont()
        self._pill_font = QFont(base)
        self._pill_font.setPixelSize(10)
        self._pill_font.setBold(True)
        self._title_font = QFont(base)
        self._title_font.setPixelSize(13)
        self._title_font.setBold(True)
        self._meta_font = QFont(base)
        self._meta_font.setPixelSize(12)
        self._upcoming_font = QFont(base)
        self._upcoming_font.setPixelSize(11)
        self._pill_metrics = QFontMetrics(self._pill_font)
        self._title_metrics = QFontMetrics(self._title_font)
        self._meta_metrics = QFontMetrics(self._meta_font)
        self._upcoming_metrics = QFontMetrics(self._upcoming_font)

    def sizeHint(self, option, index):
        return QSize(240, 52)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        if not (option.state & QStyle.State_Enabled):
            painter.setOpacity(0.55)
        rect = QRectF(option.rect.adjusted(4, 2, -4, -2))
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)

        background = QPainterPath()
        background.addRoundedRect(rect, 8, 8)
        if selected:
            painter.fillPath(background, QColor("#FFFFFF"))
            painter.setPen(QPen(QColor("#B5D8D0"), 1))
            painter.drawPath(background)
            accent = QPainterPath()
            accent.addRoundedRect(QRectF(rect.left() + 2, rect.center().y() - 11, 3, 22), 1.5, 1.5)
            painter.fillPath(accent, QColor("#3E6F69"))
        elif hovered:
            painter.fillPath(background, QColor("#FFFFFF"))

        platform = str(index.data(ROLE_PLATFORM) or "")
        label = PLATFORM_LABELS.get(platform, platform or "其他")
        fg, bg, border = PLATFORM_STYLES.get(platform, PLATFORM_STYLES["default"])
        painter.setFont(self._pill_font)
        pill_width = max(42, self._pill_metrics.horizontalAdvance(label) + 16)
        pill_rect = QRectF(rect.left() + 12, rect.center().y() - 10, pill_width, 20)
        pill_path = QPainterPath()
        pill_path.addRoundedRect(pill_rect, 10, 10)
        painter.fillPath(pill_path, QColor(bg))
        painter.setPen(QPen(QColor(border), 1))
        painter.drawPath(pill_path)
        painter.setPen(QColor(fg))
        painter.drawText(pill_rect, Qt.AlignCenter, label)

        content_left = pill_rect.right() + 10
        max_width = max(40.0, rect.right() - 10 - content_left)

        title = str(index.data(ROLE_TITLE) or "")
        painter.setFont(self._title_font)
        elided = self._title_metrics.elidedText(title, Qt.ElideRight, int(max_width))
        painter.setPen(QColor("#24302E"))
        painter.drawText(QRectF(content_left, rect.top() + 5, max_width, 19),
                         Qt.AlignLeft | Qt.AlignVCenter, elided)

        meta_parts = []
        if index.data(ROLE_YEAR):
            meta_parts.append(str(index.data(ROLE_YEAR)))
        if index.data(ROLE_KIND):
            meta_parts.append(str(index.data(ROLE_KIND)))
        if index.data(ROLE_EPISODES):
            meta_parts.append(f"{index.data(ROLE_EPISODES)} 集")
        meta_text = " · ".join(meta_parts) or "—"
        upcoming = bool(index.data(ROLE_UPCOMING))

        painter.setFont(self._meta_font)
        meta_max = max_width
        upcoming_width = 0
        if upcoming:
            upcoming_width = self._upcoming_metrics.horizontalAdvance("预约中") + 14
            meta_max = max(36.0, max_width - upcoming_width - 6)
        meta = self._meta_metrics.elidedText(meta_text, Qt.ElideRight, int(meta_max))
        painter.setPen(QColor("#5C6B67"))
        painter.drawText(QRectF(content_left, rect.top() + 25, meta_max, 16),
                         Qt.AlignLeft | Qt.AlignVCenter, meta)
        if upcoming:
            x = content_left + self._meta_metrics.horizontalAdvance(meta) + 6
            upcoming_rect = QRectF(x, rect.top() + 25.5, upcoming_width, 15)
            upcoming_path = QPainterPath()
            upcoming_path.addRoundedRect(upcoming_rect, 7.5, 7.5)
            painter.fillPath(upcoming_path, QColor("#FFF4D6"))
            painter.setPen(QColor("#7A5A12"))
            painter.setFont(self._upcoming_font)
            painter.drawText(upcoming_rect, Qt.AlignCenter, "预约中")
        painter.restore()


class EpisodeDelegate(QStyledItemDelegate):
    """分集列表：自绘圆角复选框 + 集号 + 标题"""

    def __init__(self, parent=None):
        super().__init__(parent)
        base = parent.font() if parent is not None else QFont()
        self._index_font = QFont(base)
        self._index_font.setPixelSize(12)
        self._title_font = QFont(base)
        self._title_font.setPixelSize(13)
        self._title_bold_font = QFont(self._title_font)
        self._title_bold_font.setWeight(QFont.DemiBold)
        self._index_metrics = QFontMetrics(self._index_font)
        self._title_metrics = QFontMetrics(self._title_font)
        self._title_bold_metrics = QFontMetrics(self._title_bold_font)

    def sizeHint(self, option, index):
        return QSize(220, 34)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        if not (option.state & QStyle.State_Enabled):
            painter.setOpacity(0.55)
        rect = QRectF(option.rect.adjusted(3, 1, -3, -1))
        checked = index.data(Qt.CheckStateRole) == Qt.Checked
        hovered = bool(option.state & QStyle.State_MouseOver)
        focused = bool(option.state & QStyle.State_HasFocus)

        row_path = QPainterPath()
        row_path.addRoundedRect(rect, 7, 7)
        if checked:
            painter.fillPath(row_path, QColor("#FFFFFF"))
            painter.setPen(QPen(QColor("#DCE8D3"), 1))
            painter.drawPath(row_path)
        elif hovered:
            painter.fillPath(row_path, QColor("#FFFFFF"))
        if focused:
            painter.setPen(QPen(QColor("#4F7F79"), 1))
            painter.drawPath(row_path)

        checkbox = QRectF(rect.left() + 10, rect.center().y() - 8, 16, 16)
        box_path = QPainterPath()
        box_path.addRoundedRect(checkbox, 4, 4)
        if checked:
            painter.fillPath(box_path, QColor("#3E6F69"))
            painter.setPen(QPen(QColor("#3E6F69"), 1))
            painter.drawPath(box_path)
            pen = QPen(QColor("#FFFFFF"), 2.0)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            check = QPainterPath()
            check.moveTo(checkbox.left() + 4.2, checkbox.center().y() + 0.2)
            check.lineTo(checkbox.left() + 6.9, checkbox.center().y() + 2.9)
            check.lineTo(checkbox.left() + 11.8, checkbox.center().y() - 2.9)
            painter.drawPath(check)
        else:
            painter.fillPath(box_path, QColor("#FFFFFF"))
            painter.setPen(QPen(QColor("#3E6F69") if hovered else QColor("#B9C9C1"), 1.2))
            painter.drawPath(box_path)

        label = str(index.data(ROLE_EP_LABEL) or "")
        title = str(index.data(ROLE_EP_TITLE) or "")

        painter.setFont(self._index_font)
        painter.setPen(QColor("#5C6B67"))
        painter.drawText(QRectF(rect.left() + 36, rect.top(), 38, rect.height()),
                         Qt.AlignLeft | Qt.AlignVCenter, label)

        title_font = self._title_bold_font if checked else self._title_font
        title_metrics = self._title_bold_metrics if checked else self._title_metrics
        painter.setFont(title_font)
        title_left = rect.left() + 82
        title_width = max(40.0, rect.right() - 8 - title_left)
        painter.setPen(QColor("#24302E" if checked else "#2F3B37"))
        painter.drawText(QRectF(title_left, rect.top(), title_width, rect.height()),
                         Qt.AlignLeft | Qt.AlignVCenter,
                         title_metrics.elidedText(title, Qt.ElideRight, int(title_width)))
        painter.restore()


class CheckableListWidget(QListWidget):
    """整行可点即可勾选的分集列表，同时支持空格/回车键盘切换"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pressed_item = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            item = self.itemAt(event.pos())
            if item is not None and (item.flags() & Qt.ItemIsUserCheckable):
                self.setFocus()
                self.setCurrentItem(item)
                state = Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked
                item.setCheckState(state)
                self._pressed_item = item
                event.accept()
                return
        self._pressed_item = None
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton and self.itemAt(event.pos()) is not None:
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._pressed_item is not None:
            self._pressed_item = None
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            item = self.currentItem()
            if item is not None and (item.flags() & Qt.ItemIsUserCheckable):
                state = Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked
                item.setCheckState(state)
                event.accept()
                return
        super().keyPressEvent(event)


# --------------------------------------------------------------------------- #
# 后台任务
# --------------------------------------------------------------------------- #
class SearchWorker(QThread):
    """按剧名在后台搜索，避免界面卡顿"""

    done = pyqtSignal(list, list)   # (结果列表, [(平台, 错误信息), ...])

    def __init__(self, keyword, platforms, parent=None):
        super().__init__(parent)
        self.keyword = keyword
        self.platforms = platforms

    def run(self):
        errors = []
        results = []
        try:
            results = search_series(
                self.keyword, self.platforms,
                on_error=lambda p, e: errors.append((p, str(e))))
        except Exception as e:
            errors.append(("搜索", str(e)))
        self.done.emit(results, errors)


class EpisodeLoader(QThread):
    """加载某部剧集的分集列表"""

    loaded = pyqtSignal(object, list, str)   # (entry, 分集列表, 剧名)
    failed = pyqtSignal(object, str)         # (entry, 错误信息)

    def __init__(self, factory, entry, parent=None):
        super().__init__(parent)
        self.factory = factory
        self.entry = entry

    def run(self):
        try:
            fetcher = self.factory(self.entry["platform"], entry=self.entry,
                                   full_series=True)
            episodes = fetcher.enumerate_episodes() or []
            for idx, ep in enumerate(episodes, 1):
                ep.setdefault("index", idx)
            title = getattr(fetcher, "series_title", "") or self.entry.get("title", "")
            if title == "全集弹幕":
                title = self.entry.get("title", "")
            self.loaded.emit(self.entry, episodes, title)
        except Exception as e:
            self.failed.emit(self.entry, str(e))


# --------------------------------------------------------------------------- #
# 主窗口
# --------------------------------------------------------------------------- #
class DanmuApp(QMainWindow):
    """主窗口：搜索剧集 -> 勾选分集 -> 下载弹幕"""

    CLOSE_WAIT_SECONDS = 12.0   # 关闭时异步等待后台任务的上限，超时才强制终止

    def __init__(self):
        super().__init__()
        self.fetcher = None
        self.search_worker = None
        self.episode_loader = None
        self.results = []
        self.current_entry = None
        self.current_episodes = []
        self.series_title = ""
        self.last_output_dir = ""
        self._load_token = 0
        self._search_token = 0
        self._threads = []          # 持有正在运行的线程，避免被 GC 后销毁
        self._closing = False
        self._close_timer = None
        self._close_started = 0.0
        self._close_immediate = False

        self.settings = make_settings()
        self.search_history = self._load_history()
        self._apply_palette()
        self.init_ui()
        self.setup_connections()
        self.restore_state()

    @staticmethod
    def _apply_palette():
        app = QApplication.instance()
        if app is None:
            return
        palette = app.palette()
        palette.setColor(QPalette.Window, QColor("#DEE1E7"))
        palette.setColor(QPalette.Base, QColor("#FFFFFF"))
        palette.setColor(QPalette.Text, QColor("#24302E"))
        palette.setColor(QPalette.WindowText, QColor("#24302E"))
        palette.setColor(QPalette.ButtonText, QColor("#24302E"))
        palette.setColor(QPalette.PlaceholderText, QColor("#667571"))
        palette.setColor(QPalette.Highlight, QColor("#4F7F79"))
        palette.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
        app.setPalette(palette)

    # ---- 界面 ----
    def init_ui(self):
        self.setWindowTitle(f"{APP_TITLE} v{__version__}")
        self.setMinimumSize(840, 620)
        self.resize(1040, 680)
        icon_path = resource_path("ui", "res", "run.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        self.setStyleSheet(STYLE_SHEET)

        central = QWidget()
        central.setObjectName("Central")
        central.setAttribute(Qt.WA_StyledBackground, True)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 6, 12, 8)
        root.setSpacing(0)

        self.shell = CreamShell(central)
        root.addWidget(self.shell)
        shell_layout = QVBoxLayout(self.shell)
        shell_layout.setContentsMargins(14, 8, 14, 10)
        shell_layout.setSpacing(7)
        self.shell_layout = shell_layout

        shell_layout.addLayout(self._build_header())
        shell_layout.addWidget(self._build_search_card())
        shell_layout.addWidget(self._build_content(), 1)
        shell_layout.addWidget(self._build_save_card())
        shell_layout.addWidget(self._build_banner())
        shell_layout.addLayout(self._build_progress_row())
        shell_layout.addWidget(self._build_action_bar())

        self._build_menu()

    def _build_header(self):
        title = QLabel(APP_NAME)
        title.setObjectName("HeaderTitle")
        subtitle = QLabel("输入剧名搜索，勾选要下载的分集，一键导出弹幕 XML")
        subtitle.setObjectName("HeaderSub")

        text_box = QVBoxLayout()
        text_box.setSpacing(1)
        text_box.addWidget(title)
        text_box.addWidget(subtitle)

        version_chip = QLabel(f"v{__version__}")
        version_chip.setObjectName("VersionChip")
        version_chip.setAlignment(Qt.AlignCenter)

        self.about_btn = QPushButton("关于")
        self.about_btn.setObjectName("Link")
        self.about_btn.setCursor(Qt.PointingHandCursor)
        self.about_btn.setToolTip("关于 DanmuTools（F1）")
        self.about_btn.setMinimumHeight(26)

        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(BrandMark())
        row.addSpacing(2)
        row.addLayout(text_box)
        row.addStretch(1)
        row.addWidget(version_chip)
        row.addWidget(self.about_btn)
        return row

    def _build_search_card(self):
        card = QFrame()
        card.setObjectName("SearchCard")
        card.setAttribute(Qt.WA_StyledBackground, True)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)

        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("输入剧名，如 名侦探柯南、狂飙、人生一串")
        self.keyword_input.setClearButtonEnabled(True)
        self.keyword_input.setMinimumHeight(36)
        self.keyword_input.setAccessibleName("剧集名称")
        self.keyword_input.addAction(
            QAction(_search_icon("#5C6B67"), "搜索剧集", self.keyword_input),
            QLineEdit.LeadingPosition)

        self.completer_model = QStringListModel(self.search_history, self)
        self.completer = QCompleter(self.completer_model, self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.keyword_input.setCompleter(self.completer)

        self.platform_combo = QComboBox()
        self.platform_combo.setMinimumHeight(36)
        self.platform_combo.setMinimumWidth(124)
        self.platform_combo.setToolTip("选择搜索平台，自动检测会同时查询四个平台")
        self.platform_combo.setAccessibleName("搜索平台")
        for label in PLATFORM_COMBO:
            key = PLATFORM_BY_LABEL.get(label, "auto")
            self.platform_combo.addItem(_dot_icon(PLATFORM_COLORS.get(key, "#6B7C76")), label)

        self.search_btn = QPushButton("搜索剧集")
        self.search_btn.setObjectName("Primary")
        self.search_btn.setMinimumHeight(36)
        self.search_btn.setMinimumWidth(100)
        self.search_btn.setToolTip("按剧名搜索剧集")

        layout.addWidget(self.keyword_input, 1)
        layout.addWidget(self.platform_combo)
        layout.addWidget(self.search_btn)
        return card

    def _build_content(self):
        # 左侧：候选结果
        self.result_list = QListWidget()
        self.result_list.setObjectName("ResultList")
        self.result_list.setItemDelegate(ResultDelegate(self.result_list))
        self.result_list.setUniformItemSizes(True)
        self.result_list.setMouseTracking(True)
        self.result_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.result_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.result_list.setMinimumWidth(290)
        self.result_list.setAccessibleName("搜索结果")
        self.result_list.setToolTip("单击切换剧集，右侧会加载对应分集")

        self.result_placeholder = StateView(
            "搜索你想看的剧集",
            "在上方输入剧名，结果会按平台列在这里",
            glyph="search",
        )
        self.result_stack = QStackedWidget()
        self.result_stack.addWidget(self.result_placeholder)
        self.result_stack.addWidget(self.result_list)

        left_box = CardPanel("1", "选择剧集")
        left_box.hint_label.setText("尚未搜索")
        left_box.body.addWidget(self.result_stack, 1)
        self.result_hint = left_box.hint_label

        # 右侧：分集勾选
        self.series_label = QLabel("尚未选择剧集")
        self.series_label.setObjectName("SeriesTitle")
        self.series_label.setWordWrap(True)

        self.sel_all_btn = QPushButton("全选")
        self.sel_none_btn = QPushButton("全不选")
        self.sel_invert_btn = QPushButton("反选")
        for btn in (self.sel_all_btn, self.sel_none_btn, self.sel_invert_btn):
            btn.setObjectName("Chip")
            btn.setMinimumHeight(26)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setEnabled(False)
            btn.setToolTip("加载分集后可用")

        self.range_from = QLineEdit()
        self.range_from.setFixedWidth(48)
        self.range_from.setMinimumHeight(26)
        self.range_from.setPlaceholderText("起")
        self.range_from.setAlignment(Qt.AlignCenter)
        self.range_from.setAccessibleName("起始集数")
        self.range_from.setEnabled(False)
        self.range_from.setToolTip("加载分集后可用")
        self.range_to = QLineEdit()
        self.range_to.setFixedWidth(48)
        self.range_to.setMinimumHeight(26)
        self.range_to.setPlaceholderText("止")
        self.range_to.setAlignment(Qt.AlignCenter)
        self.range_to.setAccessibleName("结束集数")
        self.range_to.setEnabled(False)
        self.range_to.setToolTip("加载分集后可用")
        self.range_btn = QPushButton("选中范围")
        self.range_btn.setObjectName("Chip")
        self.range_btn.setMinimumHeight(26)
        self.range_btn.setCursor(Qt.PointingHandCursor)
        self.range_btn.setEnabled(False)
        self.range_btn.setToolTip("加载分集后可用")
        range_btn = self.range_btn

        quick_row = QHBoxLayout()
        quick_row.setSpacing(5)
        quick_row.addWidget(self.sel_all_btn)
        quick_row.addWidget(self.sel_none_btn)
        quick_row.addWidget(self.sel_invert_btn)
        quick_row.addStretch(1)

        range_row = QHBoxLayout()
        range_row.setSpacing(5)
        range_label = QLabel("按集数范围")
        range_label.setObjectName("Hint")
        range_row.addWidget(range_label)
        range_row.addWidget(self.range_from)
        range_row.addWidget(QLabel("至"))
        range_row.addWidget(self.range_to)
        range_row.addWidget(QLabel("集"))
        range_row.addWidget(range_btn)
        range_row.addStretch(1)

        self.episode_list = CheckableListWidget()
        self.episode_list.setObjectName("EpisodeList")
        self.episode_list.setItemDelegate(EpisodeDelegate(self.episode_list))
        self.episode_list.setUniformItemSizes(True)
        self.episode_list.setMouseTracking(True)
        self.episode_list.setSelectionMode(QAbstractItemView.NoSelection)
        self.episode_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.episode_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.episode_list.setAccessibleName("分集列表")
        self.episode_list.setToolTip("点击整行即可勾选 / 取消，也可以按空格键切换")

        self.episode_placeholder = StateView(
            "选择一部剧集开始",
            "从左侧点选剧集后，这里会列出全部分集",
            glyph="episodes",
        )
        self.episode_stack = QStackedWidget()
        self.episode_stack.addWidget(self.episode_placeholder)
        self.episode_stack.addWidget(self.episode_list)

        right_box = CardPanel("2", "勾选分集")
        self.count_label = right_box.hint_label
        self.count_label.setText("共 0 集 · 已选 0 集")
        right_box.body.addWidget(self.series_label)
        right_box.body.addLayout(quick_row)
        right_box.body.addLayout(range_row)
        right_box.body.addWidget(self.episode_stack, 1)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left_box)
        splitter.addWidget(right_box)
        splitter.setStretchFactor(0, 42)
        splitter.setStretchFactor(1, 58)
        splitter.setSizes([400, 560])
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(8)
        self.splitter = splitter
        return splitter

    def _build_save_card(self):
        box = QFrame()
        box.setObjectName("SaveCard")
        box.setAttribute(Qt.WA_StyledBackground, True)
        layout = QHBoxLayout(box)
        layout.setContentsMargins(12, 7, 12, 7)
        layout.setSpacing(8)

        badge = QLabel("3")
        badge.setObjectName("StepBadge")
        badge.setFixedSize(20, 20)
        badge.setAlignment(Qt.AlignCenter)
        title = QLabel("保存位置")
        title.setObjectName("CardTitle")

        self.file_input = QLineEdit()
        self.file_input.setMinimumHeight(32)
        self.file_input.setPlaceholderText("留空保存到「下载/DanmuTools」，剧集会自动建立子文件夹")
        self.file_input.setAccessibleName("保存目录")
        self.file_input.setToolTip("弹幕会按「保存目录/剧名/集号_标题.xml」保存")
        self.file_input.addAction(
            QAction(_record_icon("#7C8985"), "保存目录", self.file_input),
            QLineEdit.LeadingPosition)
        self.browse_btn = QPushButton("浏览…")
        self.browse_btn.setMinimumHeight(32)
        self.browse_btn.setToolTip("选择弹幕保存目录")
        self.open_dir_btn = QPushButton("打开目录")
        self.open_dir_btn.setMinimumHeight(32)
        self.open_dir_btn.setToolTip("在文件管理器中打开保存目录")
        self.open_dir_btn.setEnabled(False)

        layout.addWidget(badge)
        layout.addWidget(title)
        layout.addSpacing(2)
        layout.addWidget(self.file_input, 1)
        layout.addWidget(self.browse_btn)
        layout.addWidget(self.open_dir_btn)
        return box

    def _build_banner(self):
        self.banner = QFrame()
        self.banner.setObjectName("Banner")
        self.banner.setAttribute(Qt.WA_StyledBackground, True)
        self.banner.setVisible(False)
        row = QHBoxLayout(self.banner)
        row.setContentsMargins(12, 7, 12, 7)
        row.setSpacing(8)
        self.banner_label = QLabel("")
        self.banner_label.setObjectName("BannerText")
        self.banner_label.setWordWrap(True)
        self.banner_open_btn = QPushButton("打开文件夹")
        self.banner_open_btn.setObjectName("BannerAction")
        self.banner_open_btn.setCursor(Qt.PointingHandCursor)
        self.banner_close_btn = QPushButton("关闭")
        self.banner_close_btn.setObjectName("BannerAction")
        self.banner_close_btn.setCursor(Qt.PointingHandCursor)
        row.addWidget(self.banner_label, 1)
        row.addWidget(self.banner_open_btn)
        row.addWidget(self.banner_close_btn)
        return self.banner

    def _build_progress_row(self):
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("%p%")
        self.progress_bar.setFixedHeight(18)
        self.progress_bar.setMinimumWidth(160)

        self.status_label = QLabel("输入剧名开始搜索")
        self.status_label.setObjectName("Status")
        self.status_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status_label.setMinimumWidth(0)
        self.status_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.progress_bar, 1)
        row.addWidget(self.status_label, 1)
        return row

    def _build_action_bar(self):
        bar = QFrame()
        bar.setObjectName("ActionBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        row = QHBoxLayout(bar)
        row.setContentsMargins(12, 7, 12, 7)
        row.setSpacing(8)

        self.footer_title = QLabel("准备下载")
        self.footer_title.setObjectName("FooterTitle")
        self.footer_sub = QLabel("搜索剧集并在右侧勾选要下载的分集")
        self.footer_sub.setObjectName("FooterSub")
        self.footer_sub.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.footer_sub.setMinimumWidth(0)
        left = QVBoxLayout()
        left.setSpacing(1)
        left.addWidget(self.footer_title)
        left.addWidget(self.footer_sub)

        self.stop_btn = QPushButton("停止")
        self.stop_btn.setObjectName("HeroGhost")
        self.stop_btn.setMinimumHeight(34)
        self.stop_btn.setMinimumWidth(78)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setToolTip("停止当前下载，已完成的集数会保留")

        self.download_btn = QPushButton("开始下载")
        self.download_btn.setObjectName("HeroPrimary")
        self.download_btn.setMinimumHeight(36)
        self.download_btn.setMinimumWidth(176)
        self.download_btn.setEnabled(False)
        self.download_btn.setToolTip("下载已勾选分集的弹幕（Ctrl+Enter）")

        row.addLayout(left, 1)
        row.addWidget(self.stop_btn)
        row.addWidget(self.download_btn)
        return bar

    def _build_menu(self):
        file_menu = self.menuBar().addMenu("文件(&F)")
        self.open_action = QAction("打开下载文件夹", self)
        self.open_action.triggered.connect(self.open_current_dir)
        file_menu.addAction(self.open_action)
        file_menu.addSeparator()
        quit_action = QAction("退出", self)
        quit_action.setShortcut(QKeySequence.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        help_menu = self.menuBar().addMenu("帮助(&H)")
        about_action = QAction("关于 DanmuTools", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)
        home_action = QAction("项目主页", self)
        home_action.triggered.connect(
            lambda: QDesktopServices.openUrl(QUrl(PROJECT_URL)))
        help_menu.addAction(home_action)

    def setup_connections(self):
        self.search_btn.clicked.connect(self.start_search)
        self.keyword_input.returnPressed.connect(self.start_search)
        for action in self.keyword_input.actions():
            if action.text() == "搜索剧集":
                action.triggered.connect(self.start_search)
        self.result_list.currentRowChanged.connect(self.on_result_changed)
        self.result_list.itemClicked.connect(self._on_result_item_activated)
        self.result_list.itemActivated.connect(self._on_result_item_activated)
        self.sel_all_btn.clicked.connect(lambda: self.set_all_checked(True))
        self.sel_none_btn.clicked.connect(lambda: self.set_all_checked(False))
        self.sel_invert_btn.clicked.connect(self.invert_selection)
        self.range_btn.clicked.connect(self.apply_range)
        self.range_from.returnPressed.connect(self.apply_range)
        self.range_to.returnPressed.connect(self.apply_range)
        self.episode_list.itemChanged.connect(self.update_count)
        self.browse_btn.clicked.connect(self.browse_file)
        self.open_dir_btn.clicked.connect(self.open_current_dir)
        self.banner_open_btn.clicked.connect(self.open_last_output_dir)
        self.banner_close_btn.clicked.connect(self.hide_banner)
        self.file_input.textChanged.connect(self._sync_open_dir_btn)
        self.download_btn.clicked.connect(self.start_download)
        self.stop_btn.clicked.connect(self.stop_fetch)
        self.about_btn.clicked.connect(self.show_about)

        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._focus_search)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.start_download)
        QShortcut(QKeySequence("F1"), self, activated=self.show_about)

        # 明确的键盘 Tab 顺序，覆盖完整主流程
        order = [
            self.keyword_input, self.platform_combo, self.search_btn,
            self.result_list, self.episode_list, self.sel_all_btn,
            self.sel_none_btn, self.sel_invert_btn, self.range_from,
            self.range_to, self.range_btn, self.file_input,
            self.browse_btn, self.open_dir_btn, self.download_btn,
            self.stop_btn, self.about_btn,
        ]
        for first, second in zip(order, order[1:]):
            QWidget.setTabOrder(first, second)

    def _focus_search(self):
        self.keyword_input.setFocus()
        self.keyword_input.selectAll()

    # ---- 设置持久化 ----
    def restore_state(self):
        geometry = self.settings.value("window/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        state = self.settings.value("window/splitter")
        if state is not None:
            self.splitter.restoreState(state)
        platform = self.settings.value("search/platform")
        if isinstance(platform, str) and platform in PLATFORM_COMBO:
            self.platform_combo.setCurrentText(platform)
        last_dir = self.settings.value("output/dir")
        if isinstance(last_dir, str) and last_dir:
            self.file_input.setText(last_dir)
        self._sync_open_dir_btn()

    def _sync_open_dir_btn(self, *_):
        """只在保存目录确实存在时允许「打开目录」"""
        target = self.file_input.text().strip() or default_download_dir()
        self.open_dir_btn.setEnabled(self.fetcher is None and os.path.isdir(target))

    def save_state(self):
        self.settings.setValue("window/geometry", self.saveGeometry())
        self.settings.setValue("window/splitter", self.splitter.saveState())
        self.settings.setValue("search/platform", self.platform_combo.currentText())
        self.settings.setValue("output/dir", self.file_input.text().strip())
        self.settings.sync()

    # ---- 搜索历史 ----
    def _load_history(self):
        value = self.settings.value("search/history", [])
        if isinstance(value, str):
            value = [value] if value else []
        return [str(v) for v in (value or []) if str(v).strip()][:10]

    def _remember_keyword(self, keyword):
        history = [k for k in self.search_history if k != keyword]
        history.insert(0, keyword)
        self.search_history = history[:10]
        self.settings.setValue("search/history", self.search_history)
        self.settings.sync()
        self.completer_model.setStringList(self.search_history)

    # ---- 搜索 ----
    def _track_thread(self, thread):
        """记录后台线程；结束后移除引用并 deleteLater，避免对象累积"""
        if thread is None or thread in self._threads:
            return
        self._threads.append(thread)
        thread.finished.connect(lambda t=thread: self._on_thread_finished(t))

    def _on_thread_finished(self, thread):
        if thread in self._threads:
            self._threads.remove(thread)
        if thread is self.search_worker:
            self.search_worker = None
        if thread is self.episode_loader:
            self.episode_loader = None
        thread.deleteLater()

    def start_search(self):
        if self.search_worker is not None and self.search_worker.isRunning():
            return
        keyword = self.keyword_input.text().strip()
        if not keyword:
            QMessageBox.warning(self, "提示", "请输入剧集名称")
            self.keyword_input.setFocus()
            return
        platform = PLATFORM_BY_LABEL.get(self.platform_combo.currentText())
        platforms = [platform] if platform else None
        self._remember_keyword(keyword)

        self._search_token += 1
        token = self._search_token
        self.results = []
        self.current_entry = None
        self.result_list.clear()
        self.result_stack.setCurrentIndex(0)
        self.result_placeholder.set_state(
            f"正在搜索「{keyword}」", "正在查询各平台，请稍候…", busy=True)
        self.result_hint.setText("搜索中…")
        self.set_episodes([], "")
        self.series_label.setText("尚未选择剧集")
        self.episode_placeholder.set_state(
            "选择一部剧集开始", "从左侧点选剧集后，这里会列出全部分集",
            glyph="episodes", busy=False)
        self.episode_stack.setCurrentIndex(0)
        self.set_status(f"正在搜索「{keyword}」…")
        self.hide_banner()
        self.search_btn.setEnabled(False)
        self.search_btn.setText("搜索中…")
        self.keyword_input.setEnabled(False)
        self.platform_combo.setEnabled(False)

        self.search_worker = SearchWorker(keyword, platforms, self)
        self.search_worker.done.connect(
            lambda results, errors, t=token: self.on_search_done(results, errors, t))
        self._track_thread(self.search_worker)
        self.search_worker.start()

    def on_search_done(self, results, errors, token=None):
        if token is not None and token != self._search_token:
            return      # 过期结果（用户已重新搜索）
        self.search_btn.setEnabled(True)
        self.search_btn.setText("搜索剧集")
        self.keyword_input.setEnabled(True)
        self.platform_combo.setEnabled(True)
        self.results = results
        self.result_list.blockSignals(True)
        self.result_list.setUpdatesEnabled(False)
        try:
            self.result_list.clear()
            for entry in results:
                label = self._entry_label(entry)
                extra = entry.get("extra") or {}
                tip = [label]
                if extra.get("author"):
                    tip.append(f'UP主：{extra["author"]}')
                if extra.get("duration"):
                    tip.append(f'时长：{extra["duration"]}')
                if extra.get("play"):
                    tip.append(f'{extra["play"]} 播放')
                item = QListWidgetItem(label)
                item.setData(ROLE_PLATFORM, entry.get("platform") or "")
                item.setData(ROLE_TITLE, entry.get("title") or "")
                item.setData(ROLE_KIND, entry.get("kind") or "")
                item.setData(ROLE_YEAR, entry.get("year") or "")
                item.setData(ROLE_EPISODES, entry.get("episodes") or "")
                item.setData(ROLE_UPCOMING, bool(entry.get("upcoming")))
                item.setToolTip("\n".join(tip))
                self.result_list.addItem(item)
        finally:
            self.result_list.setUpdatesEnabled(True)
            self.result_list.blockSignals(False)

        if not results:
            detail = ""
            if errors:
                detail = "\n" + "；".join(
                    f"{PLATFORM_LABELS.get(p, p)}：{e}" for p, e in errors[:2])
            self.result_stack.setCurrentIndex(0)
            self.result_placeholder.set_state(
                "没有找到相关剧集",
                "可尝试缩短关键词、更换平台，或换个剧名再试" + detail,
                glyph="empty", busy=False)
            self.result_hint.setText("未找到剧集")
            self.set_status("未找到剧集")
            return

        self.result_stack.setCurrentIndex(1)
        self.result_placeholder.stop_busy()
        self.result_hint.setText(f"{len(results)} 个结果 · 单击切换")
        self.set_status(f"找到 {len(results)} 个剧集")
        self.result_list.scrollToTop()
        self.result_list.setCurrentRow(0)

    @staticmethod
    def _entry_label(entry):
        platform = PLATFORM_LABELS.get(entry.get("platform"), entry.get("platform") or "")
        meta = []
        if entry.get("year"):
            meta.append(str(entry["year"]))
        if entry.get("kind"):
            meta.append(str(entry["kind"]))
        if entry.get("episodes"):
            meta.append(f'{entry["episodes"]} 集')
        text = f'[{platform}] {entry.get("title") or ""}'
        if meta:
            text += "（" + " · ".join(meta) + "）"
        if entry.get("upcoming"):
            text += " 【预约中】"
        return text

    def on_result_changed(self, row):
        if row < 0 or row >= len(self.results):
            return
        entry = self.results[row]
        if entry is self.current_entry:
            return
        self.current_entry = entry
        self.load_episodes(entry)

    def _on_result_item_activated(self, item):
        """加载失败后再次点击/回车同一候选时重新加载（current_entry 已清空）"""
        if item is None:
            return
        row = self.result_list.row(item)
        if 0 <= row < len(self.results):
            entry = self.results[row]
            if entry is not self.current_entry:
                self.on_result_changed(row)

    # ---- 分集 ----
    def show_placeholder_episodes(self, text=None):
        if text:
            self.episode_placeholder.setText(text)
        self.episode_stack.setCurrentIndex(0)

    def load_episodes(self, entry):
        self._load_token += 1
        token = self._load_token
        self.set_episodes([], "")
        self.series_label.setText(f'正在加载分集：{entry.get("title") or ""}…')
        self.episode_placeholder.set_state(
            "正在加载分集…",
            f'正在获取「{entry.get("title") or ""}」的剧集列表',
            busy=True)
        self.episode_stack.setCurrentIndex(0)
        self.count_label.setText("正在加载分集…")
        self.set_status("正在加载分集…")

        self.episode_loader = EpisodeLoader(self._make_fetcher, entry, self)
        self.episode_loader.loaded.connect(
            lambda e, eps, title: self.on_episodes_loaded(e, eps, title, token))
        self.episode_loader.failed.connect(
            lambda e, msg: self.on_episodes_failed(e, msg, token))
        self._track_thread(self.episode_loader)
        self.episode_loader.start()

    def on_episodes_loaded(self, entry, episodes, title, token):
        if token != self._load_token or entry is not self.current_entry:
            return   # 用户已经切换到别的剧集
        if not episodes and entry.get("upcoming") and self.result_list.count() > 1:
            # 预约中的剧集没有正片，自动跳到下一个候选
            row = self.result_list.currentRow()
            if 0 <= row < self.result_list.count() - 1:
                self.result_list.setCurrentRow(row + 1)
                return
        if not episodes:
            # 允许再次点击当前结果重试（例如接口临时维护/网络抖动）
            self.current_entry = None
        self.set_episodes(episodes, title)
        if not episodes:
            self.episode_placeholder.set_state(
                "未获取到分集",
                "这部剧可能尚未开播或已下架，换一个候选试试",
                glyph="empty", busy=False)
            self.episode_stack.setCurrentIndex(0)
            self.count_label.setText("共 0 集 · 已选 0 集")
            self.set_status("未获取到分集，请换一部剧集")
            return
        check_all = len(episodes) <= AUTO_CHECK_LIMIT
        self.episode_list.blockSignals(True)
        self.episode_list.setUpdatesEnabled(False)
        try:
            for row in range(self.episode_list.count()):
                item = self.episode_list.item(row)
                item.setCheckState(Qt.Checked if check_all else Qt.Unchecked)
        finally:
            self.episode_list.setUpdatesEnabled(True)
            self.episode_list.blockSignals(False)
        self.episode_placeholder.stop_busy()
        self.update_count()
        hint = "默认已全选" if check_all else "默认未选，请勾选要下载的分集"
        self.set_status(f"已加载 {len(episodes)} 集 · {hint}")

    def on_episodes_failed(self, entry, message, token):
        if token != self._load_token:
            return
        # 保留结果行，但清掉 current_entry，让再次点击/回车能重试同一候选
        self.current_entry = None
        self.set_episodes([], "")
        self.series_label.setText(entry.get("title") or "尚未选择剧集")
        self.episode_placeholder.set_state(
            "分集加载失败", message + "\n可重新点击该候选重试", glyph="error", busy=False)
        self.episode_stack.setCurrentIndex(0)
        self.count_label.setText("共 0 集 · 已选 0 集")
        self.set_status("分集加载失败")
        QMessageBox.warning(self, "加载失败", f"获取分集列表失败：{message}")

    def set_episodes(self, episodes, title):
        self.current_episodes = episodes
        self.series_title = title
        self.episode_list.blockSignals(True)
        self.episode_list.setUpdatesEnabled(False)
        try:
            self.episode_list.clear()
            width = max(2, len(str(len(episodes) or 1)))
            for idx, ep in enumerate(episodes, 1):
                ep_index = ep.get("index") or idx
                ep_title = strip_episode_prefix(ep.get("title"), ep_index)
                label = f'{ep_index:0{width}d}'
                text = f"{label}. {ep_title}"
                item = QListWidgetItem(text)
                item.setData(Qt.UserRole, idx - 1)
                item.setData(ROLE_EP_INDEX, ep_index)
                item.setData(ROLE_EP_LABEL, label)
                item.setData(ROLE_EP_TITLE, ep_title)
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Unchecked)
                item.setToolTip(ep_title)
                self.episode_list.addItem(item)
        finally:
            self.episode_list.setUpdatesEnabled(True)
            self.episode_list.blockSignals(False)

        has_eps = bool(episodes)
        for w in (self.sel_all_btn, self.sel_none_btn, self.sel_invert_btn,
                  self.range_from, self.range_to, self.range_btn):
            w.setEnabled(has_eps)
            w.setToolTip("" if has_eps else "加载分集后可用")
        if has_eps:
            # 集数统一显示在卡片右上角的计数里，标题只展示剧名，避免重复
            self.series_label.setText(title or "剧集")
            self.episode_stack.setCurrentIndex(1)
        else:
            self.series_label.setText(title or "尚未选择剧集")
        self.update_count()

    def set_all_checked(self, checked):
        state = Qt.Checked if checked else Qt.Unchecked
        self.episode_list.blockSignals(True)
        self.episode_list.setUpdatesEnabled(False)
        try:
            for row in range(self.episode_list.count()):
                self.episode_list.item(row).setCheckState(state)
        finally:
            self.episode_list.setUpdatesEnabled(True)
            self.episode_list.blockSignals(False)
        self.update_count()

    def invert_selection(self):
        self.episode_list.blockSignals(True)
        self.episode_list.setUpdatesEnabled(False)
        try:
            for row in range(self.episode_list.count()):
                item = self.episode_list.item(row)
                item.setCheckState(Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked)
        finally:
            self.episode_list.setUpdatesEnabled(True)
            self.episode_list.blockSignals(False)
        self.update_count()

    def apply_range(self):
        if not self.current_episodes:
            QMessageBox.warning(self, "提示", "请先加载分集，再按集数范围选择")
            return
        try:
            start = int(self.range_from.text().strip())
            end = int(self.range_to.text().strip())
        except ValueError:
            QMessageBox.warning(self, "提示", "请在范围里输入数字，例如 3 到 12")
            return
        if start > end:
            start, end = end, start
        indices = []
        for row, ep in enumerate(self.current_episodes):
            try:
                indices.append(int(ep.get("index") or (row + 1)))
            except (TypeError, ValueError):
                indices.append(row + 1)
        low, high = min(indices), max(indices)
        if start < low or end > high:
            QMessageBox.warning(
                self, "提示",
                f"请输入 {low}–{high} 之间的集数范围，当前选择未改动")
            return
        self.episode_list.blockSignals(True)
        self.episode_list.setUpdatesEnabled(False)
        try:
            for row in range(self.episode_list.count()):
                item = self.episode_list.item(row)
                ep = self.current_episodes[row]
                ep_index = ep.get("index") or (row + 1)
                item.setCheckState(Qt.Checked if start <= ep_index <= end else Qt.Unchecked)
        finally:
            self.episode_list.setUpdatesEnabled(True)
            self.episode_list.blockSignals(False)
        self.update_count()

    def checked_episodes(self):
        selected = []
        for row in range(self.episode_list.count()):
            item = self.episode_list.item(row)
            if item.checkState() != Qt.Checked:
                continue
            ep = self.current_episodes[row]
            selected.append(dict(ep))
        return selected

    def update_count(self, *_):
        total = self.episode_list.count()
        chosen = self._chosen_count()
        self.count_label.setText(f"共 {total} 集 · 已选 {chosen} 集")
        if total and chosen:
            self.footer_title.setText(f"已选 {chosen} / {total} 集")
            self.footer_sub.setText("将按集保存为独立 XML 文件")
        elif total:
            self.footer_title.setText("尚未选择分集")
            self.footer_sub.setText("在右侧勾选要下载的分集")
        else:
            self.footer_title.setText("准备下载")
            self.footer_sub.setText("搜索剧集并在右侧勾选要下载的分集")
        self.download_btn.setText(f"下载 {chosen} 集弹幕" if chosen else "开始下载")
        self.download_btn.setEnabled(chosen > 0 and self.fetcher is None)

    # ---- 下载 ----
    def _output_dir(self):
        out = self.file_input.text().strip()
        return out or default_download_dir()

    def start_download(self):
        if self.fetcher is not None:
            return
        if not self.current_entry:
            QMessageBox.warning(self, "提示", "请先搜索并选择剧集")
            return
        episodes = self.checked_episodes()
        if not episodes:
            QMessageBox.warning(self, "提示", "请至少勾选一集")
            return
        if len(episodes) > CONFIRM_LIMIT:
            answer = QMessageBox.question(
                self, "确认下载",
                f"已勾选 {len(episodes)} 集，逐集下载弹幕需要较长时间。\n\n确定继续吗？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return

        out = self._output_dir()
        self.file_input.setText(out)
        try:
            os.makedirs(out, exist_ok=True)
        except OSError as e:
            QMessageBox.critical(self, "错误", f"无法创建保存目录：{e}")
            return
        self._sync_open_dir_btn()

        try:
            self.fetcher = self._make_fetcher(
                self.current_entry["platform"],
                keyword=self.keyword_input.text().strip(),
                entry=self.current_entry,
                full_series=True,
                episodes=episodes,
            )
        except Exception as e:
            QMessageBox.critical(self, "错误", str(e))
            return

        self.fetcher.progress.connect(self.update_progress)
        self.fetcher.series_status.connect(self.on_series_status)
        self.fetcher.series_finished.connect(
            lambda results, ok: self.on_series_finish(results, ok, out))
        self.fetcher.error.connect(self.show_error)

        self.hide_banner()
        self.set_busy(True)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")
        self.footer_title.setText(f"正在下载 {len(episodes)} 集")
        self.footer_sub.setText("下载过程中可随时停止")
        self.set_status(f"开始下载 {len(episodes)} 集…")
        self.fetcher.start()

    def stop_fetch(self):
        if self.fetcher:
            self.stop_btn.setEnabled(False)
            self.footer_sub.setText("正在停止，请稍候…")
            self.set_status("正在停止…")
            self._request_fetcher_stop(self.fetcher)

    @staticmethod
    def _request_fetcher_stop(fetcher):
        """非阻塞请求停止；不等待网络请求返回，也不冻结界面"""
        if hasattr(fetcher, "request_stop"):
            fetcher.request_stop()
        else:
            fetcher.running = False
            fetcher.quit()

    def update_progress(self, value):
        self.progress_bar.setValue(int(value))

    def on_series_status(self, msg):
        self.set_status(msg)
        match = re.search(r"第 (\d+)/(\d+) 集", msg)
        if match:
            self.progress_bar.setFormat(
                f"第 {match.group(1)}/{match.group(2)} 集 · %p%")

    def show_error(self, msg):
        self.set_status(f"错误：{msg}")
        self.show_banner(f"下载失败：{msg}", ok=False)
        self.reset_ui(force_stop=True)
        QMessageBox.critical(self, "错误", msg)

    def set_busy(self, busy):
        """下载中锁定会改变选中状态的控件，避免状态错乱"""
        for w in (self.search_btn, self.keyword_input, self.platform_combo,
                  self.result_list, self.episode_list, self.browse_btn,
                  self.about_btn):
            w.setEnabled(not busy)
        has_eps = bool(self.current_episodes)
        for w in (self.sel_all_btn, self.sel_none_btn, self.sel_invert_btn,
                  self.range_from, self.range_to, self.range_btn):
            w.setEnabled((not busy) and has_eps)
        if busy:
            self.open_dir_btn.setEnabled(False)
        else:
            self._sync_open_dir_btn()
        self.download_btn.setEnabled(False if busy else self._chosen_count() > 0)
        self.stop_btn.setEnabled(busy)

    def _chosen_count(self):
        return sum(1 for row in range(self.episode_list.count())
                   if self.episode_list.item(row).checkState() == Qt.Checked)

    # ---- 保存 ----
    @staticmethod
    def _safe_filename(name):
        """去除文件名中的非法字符、控制字符，并去掉结尾的点/空格（Windows 不允许）"""
        name = re.sub(r'[\\/:*?"<>|\r\n\t]', "", name or "")
        name = re.sub(r"[\x00-\x1f]", "", name).strip()
        name = name.rstrip(" .")
        return name[:80].rstrip(" .") or ""

    def on_series_finish(self, results, completed, out):
        try:
            results = results or []
            if not results:
                if not completed:
                    self.set_status("已停止：尚未保存任何分集")
                    self.show_banner("已停止，尚未保存任何分集。", ok=True, can_open=False)
                else:
                    self.set_status("未获取到任何弹幕数据")
                    self.show_banner("未获取到任何弹幕数据，请稍后重试或换一个剧集",
                                     ok=False, can_open=False)
                return

            folder = out or default_download_dir()
            series_title = self._safe_filename(self.series_title) or "剧集"
            series_dir = os.path.join(folder, series_title)
            os.makedirs(series_dir, exist_ok=True)

            saved, ceiling = 0, 0
            failed_count = 0
            first_error = ""
            for item in results:
                if isinstance(item, dict):
                    index = item.get("index") or 0
                    title = item.get("title") or ""
                    danmu = item.get("danmu") or []
                    if item.get("error"):
                        failed_count += 1
                        if not first_error:
                            first_error = str(item.get("error"))
                else:   # 兼容旧的 (title, danmu) 结构
                    index, title, danmu = 0, item[0], item[1]
                if not danmu:
                    continue
                if index:
                    width = max(2, len(str(index)))
                    prefix = f"{index:0{width}d}"
                else:
                    ceiling += 1
                    prefix = f"{ceiling:02d}"
                # B站等平台的分集标题自带「3 标题」前缀，编号已经在文件名里，去掉重复
                title = strip_episode_prefix(title, index)
                safe_title = self._safe_filename(title)
                if not safe_title:
                    safe_title = f"第{index}集" if index else f"第{ceiling}集"
                filename = os.path.join(series_dir, f"{prefix}_{safe_title}.xml")
                save_as_bilibili_xml(danmu, filename)
                saved += 1

            no_danmu = max(0, len(results) - saved - failed_count)
            done_word = "完成" if completed else "已停止"
            if saved == 0:
                try:
                    if os.path.isdir(series_dir) and not os.listdir(series_dir):
                        os.rmdir(series_dir)
                except OSError:
                    pass
                if not completed:
                    detail = f"{done_word}：尚未保存任何分集"
                    if failed_count:
                        detail += f"（{failed_count} 集失败）"
                    self.set_status(detail)
                    self.show_banner(
                        detail + (f"\n首个错误：{first_error}" if first_error else ""),
                        ok=(failed_count == 0), can_open=False)
                elif failed_count:
                    summary = f"{failed_count} 集获取失败"
                    if no_danmu:
                        summary += f"，另有 {no_danmu} 集无弹幕"
                    head = "下载失败" if (completed and failed_count == len(results)) else done_word
                    status = f"{head}：{summary}"
                    self.set_status(status)
                    self.show_banner(
                        status + (f"\n首个错误：{first_error}" if first_error else ""),
                        ok=False, can_open=False)
                else:
                    self.set_status(f"{done_word}：所选分集暂无弹幕（共 {len(results)} 集）")
                    self.show_banner(
                        f"{done_word}，但所选 {len(results)} 集都没有获取到弹幕。"
                        "可能该视频已关闭弹幕或弹幕尚未生成。", ok=False, can_open=False)
                return

            self.last_output_dir = series_dir
            if completed:
                self.progress_bar.setValue(100)
            tip = f"{done_word}：已保存 {saved} 集弹幕"
            if failed_count:
                tip += f"，{failed_count} 集失败"
            if no_danmu:
                tip += f"，{no_danmu} 集无弹幕已跳过"
            self.set_status(tip)
            banner = (f"{done_word}：已保存 {saved} 集弹幕"
                      + (f"，{failed_count} 集失败" if failed_count else "")
                      + (f"，{no_danmu} 集无弹幕已跳过" if no_danmu else ""))
            if failed_count and first_error:
                banner += f"\n首个错误：{first_error}"
            self.show_banner(
                banner + f"\n保存目录：{series_dir}",
                ok=(failed_count == 0), can_open=True)

        except Exception as e:
            self.set_status(f"保存失败：{e}")
            self.show_banner(f"文件保存失败：{e}", ok=False, can_open=False)

        finally:
            self.reset_ui()

    # ---- 反馈 ----
    def set_status(self, text):
        self.status_label.setText(text)
        self.status_label.setToolTip(text)

    def show_banner(self, text, ok=True, can_open=True):
        self.banner_label.setText(text)
        self.banner.setStyleSheet(BANNER_OK_STYLE if ok else BANNER_ERR_STYLE)
        self.banner_open_btn.setVisible(can_open)
        self.banner.setVisible(True)

    def hide_banner(self):
        self.banner.setVisible(False)

    def open_current_dir(self):
        """打开当前保存位置（保存卡片上的「打开目录」/ 菜单项）"""
        self.open_output_dir(prefer_last=False)

    def open_last_output_dir(self):
        """打开最近一次实际写入的分集目录（完成提示条上的「打开文件夹」）"""
        self.open_output_dir(prefer_last=True)

    def open_output_dir(self, prefer_last=False):
        if prefer_last and self.last_output_dir:
            target = self.last_output_dir
        else:
            target = self.file_input.text().strip() or default_download_dir()
        if not os.path.isdir(target):
            try:
                os.makedirs(target, exist_ok=True)
            except OSError:
                QMessageBox.warning(self, "提示", f"目录不存在：{target}")
                return
        QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    def show_about(self):
        QMessageBox.about(
            self, f"关于 {APP_NAME}",
            f"<h3>{APP_TITLE} v{__version__}</h3>"
            "<p>多平台弹幕下载工具：按剧名搜索剧集，勾选分集后批量下载弹幕，"
            "导出为 Bilibili 兼容 XML。</p>"
            "<p>支持平台：爱奇艺、腾讯视频、哔哩哔哩（番剧/纪录片/普通视频）、优酷</p>"
            f'<p>项目主页：<a href="{PROJECT_URL}">{PROJECT_URL}</a></p>'
               "<p style='color:#5C6B67'>仅供学习研究使用，请遵守各平台服务条款。</p>")

    # ---- 其他 ----
    def browse_file(self):
        start = self.file_input.text().strip() or default_download_dir()
        path = QFileDialog.getExistingDirectory(self, "选择保存路径", start)
        if path:
            self.file_input.setText(path)
            self.open_dir_btn.setEnabled(True)

    def _make_fetcher(self, platform, url=None, keyword=None, entry=None,
                      full_series=False, episodes=None):
        kwargs = dict(url=url, full_series=full_series, keyword=keyword,
                      entry=entry, episodes=episodes)
        if platform == "iqiyi":
            return IqiyiFetcher(**kwargs)
        if platform == "tencent":
            return TencentFetcher(**kwargs)
        if platform == "bilibili":
            return BilibiliFetcher(**kwargs)
        if platform == "youku":
            return YoukuFetcher(**kwargs)
        raise ValueError("不支持的平台")

    def reset_ui(self, force_stop=False):
        fetcher = self.fetcher
        if fetcher is not None:
            if force_stop or fetcher.isRunning():
                self._request_fetcher_stop(fetcher)
            if fetcher.isRunning():
                # 不让已结束的 UI 流程同步等待线程；保留引用到线程真正结束
                self._track_thread(fetcher)
        self.fetcher = None
        self.set_busy(False)
        self.progress_bar.setFormat("%p%")
        self.update_count()

    def closeEvent(self, event):
        """非阻塞地停止后台任务，待线程退出后自动关闭窗口"""
        if self._close_immediate:
            self._close_immediate = False
            event.accept()
            return
        if self._closing:
            event.ignore()
            return

        fetcher_running = self.fetcher is not None and self.fetcher.isRunning()
        if fetcher_running:
            answer = QMessageBox.question(
                self, "正在下载",
                "弹幕还在下载中，退出会中断当前进度。\n\n确定要退出吗？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                event.ignore()
                return
        try:
            self.save_state()
        except Exception:
            pass

        workers = self._active_workers()
        if not workers:
            event.accept()
            return

        # 有后台任务：请求停止，但不在 UI 线程 wait()，关闭事件先忽略；
        # 等所有线程结束后由 _check_closing() 自动再次 close。
        self._closing = True
        if self.fetcher is not None:
            self._request_fetcher_stop(self.fetcher)
        for thread in workers:
            try:
                thread.quit()
                thread.requestInterruption()
            except Exception:
                pass
        self.setEnabled(False)
        self.set_status(f"正在停止后台任务（{len(workers)} 个），完成后自动关闭窗口…")
        self._close_started = time.monotonic()
        if self._close_timer is None:
            self._close_timer = QTimer(self)
            self._close_timer.setInterval(100)
            self._close_timer.timeout.connect(self._check_closing)
        self._close_timer.start()
        event.ignore()

    def _active_workers(self):
        workers = []
        candidates = [self.fetcher, self.search_worker, self.episode_loader]
        candidates.extend(list(self._threads))
        for thread in candidates:
            if thread is None or thread in workers:
                continue
            try:
                if thread.isRunning():
                    workers.append(thread)
            except RuntimeError:
                # 底层 C++ 对象已经 deleteLater，忽略
                pass
        return workers

    def _check_closing(self):
        if not self._closing:
            if self._close_timer is not None:
                self._close_timer.stop()
            return
        workers = self._active_workers()
        if not workers:
            self._finish_close()
            return
        if time.monotonic() - self._close_started >= self.CLOSE_WAIT_SECONDS:
            # 最后的兜底：个别请求长时间不返回时，超时才终止线程再关闭
            for thread in workers:
                try:
                    thread.terminate()
                    thread.wait(200)
                except Exception:
                    pass
            self._finish_close()

    def _finish_close(self):
        if self._close_timer is not None:
            self._close_timer.stop()
        self._closing = False
        self._close_immediate = True
        self.close()


# --------------------------------------------------------------------------- #
# 工具函数（与界面共用的纯函数）
# --------------------------------------------------------------------------- #
def resource_path(*parts):
    """打包成 exe 后从 _MEIPASS 取资源，源码运行时从项目目录取"""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, *parts)
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), *parts)


def make_settings():
    """统一设置存储：ini 文件（%APPDATA%\\DanmuTools\\DanmuTools.ini），便于便携使用"""
    return QSettings(QSettings.IniFormat, QSettings.UserScope, APP_NAME, APP_NAME)


def strip_episode_prefix(title, index):
    """分集标题自带「3 标题」这类集号前缀时剥掉，避免和文件编号重复"""
    title = title or ""
    if not index or not title:
        return title
    match = re.match(r"^\s*(\d+)\s*[\.、:：\-—]?\s+", title)
    if match and int(match.group(1)) == index:
        rest = title[match.end():].strip()
        return rest or title.strip()
    return title.strip()


def default_download_dir():
    """默认保存目录：系统下载目录下的 DanmuTools"""
    base = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
    if not base:
        base = os.path.expanduser("~")
    return os.path.normpath(os.path.join(base, "DanmuTools"))
