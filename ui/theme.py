"""柔彩奶油仪表盘主题（pastel-soft-ui）。

颜色按角色命名；本文件是界面样式 token 与 QSS 的唯一来源。
主色系：灰紫画布、奶油外壳、薄荷/青柠/蜜桃粉彩面板、唯一深鼠尾草绿主卡。
"""

# 角色 -> 色值（与 .dsh/skills/pastel-soft-ui/references/style-guide.md 对齐）
PALETTE = {
    "canvas": "#DEE1E7",
    "shell": "#FEF9F6",
    "surface": "#FFFFFF",
    "surface_soft": "#FCFBF7",
    "ink": "#24302E",
    "ink_soft": "#5C6B67",
    "ink_muted": "#667571",
    "line": "#ECE8E2",
    "line_strong": "#E7E2DB",
    "mint_50": "#F2FBF8",
    "mint_100": "#E8FAF6",
    "mint_200": "#D5EAE7",
    "lime_100": "#F8FFD4",
    "lime_50": "#FBFEEF",
    "peach_50": "#FFF7F1",
    "peach_100": "#FFF0E5",
    "peach_200": "#F8E3D3",
    "sage_300": "#9FC2BC",
    "sage_500": "#6B9E9A",
    "sage_600": "#4F7F79",
    "sage_700": "#3E6F69",
    "sage_800": "#335C57",
    "sage_900": "#243F3B",
    "focus": "#2F6B5F",
}

# 平台识别色：只有圆点使用，文字始终给出平台名称，不靠颜色单独区分。
PLATFORM_COLORS = {
    "iqiyi": "#2F6B5F",
    "tencent": "#B8733F",
    "bilibili": "#C56B7A",
    "youku": "#5F7896",
    "auto": "#6B7C76",
}

# (文字色, 背景色, 边框色) —— 浅粉彩底 + 深色字，保证徽标文字对比度。
PLATFORM_STYLES = {
    "iqiyi": ("#2F6B5F", "#E8FAF6", "#BDE4DC"),
    "tencent": ("#8A4B2B", "#FFF0E5", "#F3D0BA"),
    "bilibili": ("#9B3B50", "#FDF0F2", "#F6CBD3"),
    "youku": ("#44576E", "#EEF2F7", "#CFD9E6"),
    "default": ("#4B5563", "#F3F4F6", "#E5E7EB"),
}

STYLE_SHEET = """
QWidget {
    color: #24302E;
    font-family: "Microsoft YaHei UI", "Segoe UI", "PingFang SC";
    font-size: 13px;
}
QMainWindow { background: #DEE1E7; }
QWidget#Central {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #E4E6EC, stop:1 #DEE1E7);
}
QFrame#Shell {
    background: #FEF9F6;
    border: 1px solid #FFFFFF;
    border-radius: 20px;
}

QLabel#HeaderTitle { font-size: 20px; font-weight: 700; color: #24302E; }
QLabel#HeaderSub { color: #5C6B67; font-size: 12px; }
QLabel#VersionChip {
    background: #EAF1C6; color: #4C5A27; border-radius: 10px;
    padding: 2px 8px; font-size: 11px; font-weight: 600;
}
QLabel#CardTitle { font-size: 13px; font-weight: 600; color: #24302E; }
QLabel#StepBadge {
    background: #E8F4EF; color: #2F5F54; border-radius: 7px;
    font-size: 11px; font-weight: 700;
}
QLabel#Hint { color: #5C6B67; font-size: 12px; }
QLabel#SeriesTitle { font-size: 14px; font-weight: 600; color: #24302E; }
QLabel#StateTitle { font-size: 14px; font-weight: 600; color: #34443F; }
QLabel#StateSub { font-size: 12px; color: #5C6B67; }
QLabel#FooterTitle { font-size: 13px; font-weight: 600; color: #24302E; }
QLabel#FooterSub { font-size: 12px; color: #5C6B67; }
QLabel#Status { color: #5C6B67; font-size: 12px; }

QFrame#Card, QFrame#SearchCard, QFrame#SaveCard, QFrame#ActionBar {
    background: #FFFFFF;
    border: 1px solid #ECE8E2;
    border-radius: 12px;
}
QFrame#SearchCard {
    background: #FFF7F1;
    border: 1px solid #F1E1D4;
    border-radius: 13px;
}
QFrame#SaveCard { background: #FFFDF9; }
QFrame#ActionBar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #4A7C76, stop:1 #3E6F69);
    border: 1px solid #3E6F69;
    border-radius: 14px;
}
QFrame#ActionBar QLabel#FooterTitle { color: #FFFFFF; font-size: 14px; font-weight: 700; }
QFrame#ActionBar QLabel#FooterSub { color: #FFFFFF; font-size: 12px; }
QFrame#Banner { border-radius: 9px; }

QWidget#StateView {
    background: #FCFBF7;
    border: 1px dashed #D8D2C8;
    border-radius: 10px;
}

QLineEdit {
    border: 1px solid #E7E2DB;
    border-radius: 8px;
    padding: 0 10px;
    background: #FFFFFF;
    color: #24302E;
    selection-background-color: #4F7F79;
    selection-color: #FFFFFF;
}
QLineEdit:hover { border-color: #CFC5BA; }
QLineEdit:focus { border: 1px solid #3E6F69; }
QLineEdit:disabled { background: #F5F2EE; color: #7C8985; border-color: #ECE8E2; }

QComboBox {
    border: 1px solid #E7E2DB;
    border-radius: 8px;
    padding: 0 10px;
    background: #FFFFFF;
    color: #24302E;
}
QComboBox:hover { border-color: #CFC5BA; }
QComboBox:focus { border: 1px solid #3E6F69; }
QComboBox:disabled { background: #F5F2EE; color: #7C8985; border-color: #ECE8E2; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox QAbstractItemView {
    border: 1px solid #E7E2DB;
    background: #FFFFFF;
    padding: 4px;
    outline: 0;
    selection-background-color: #E8FAF6;
    selection-color: #24302E;
}
QComboBox QAbstractItemView::item {
    min-height: 28px;
    padding: 4px 8px;
    border-radius: 5px;
}

QPushButton {
    border: 1px solid #E7E2DB;
    border-radius: 8px;
    padding: 5px 12px;
    background: #FFFFFF;
    color: #24302E;
    font-weight: 500;
}
QPushButton:hover { background: #FBF7F2; border-color: #D4CBC0; }
QPushButton:pressed { background: #F3EDE6; }
QPushButton:focus { border: 1px solid #3E6F69; }
QPushButton:disabled { color: #8C9894; background: #F5F2EE; border-color: #ECE8E2; }

QPushButton#Primary {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4F7F79, stop:1 #3E6F69);
    color: #FFFFFF;
    border: 1px solid #3E6F69;
    font-weight: 600;
}
QPushButton#Primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4A7C76, stop:1 #345E59);
    border-color: #345E59;
}
QPushButton#Primary:pressed { background: #2F5650; border-color: #2F5650; }
QPushButton#Primary:focus { border: 1px solid #24302E; }
QPushButton#Primary:disabled {
    background: #D5E2DE; border-color: #D5E2DE; color: #465F5A;
}

QPushButton#HeroPrimary {
    background: #FFF0E5;
    color: #24302E;
    border: 1px solid #FFF0E5;
    font-weight: 700;
}
QPushButton#HeroPrimary:hover { background: #FFE6D5; border-color: #FFE6D5; }
QPushButton#HeroPrimary:pressed { background: #F8D9C6; border-color: #F8D9C6; }
QPushButton#HeroPrimary:focus { border: 2px solid #F8FFD4; }
QPushButton#HeroPrimary:disabled {
    background: #4A7C76; border-color: #779F99; color: #D9E9E5;
}

QPushButton#HeroGhost {
    background: #4A7C76;
    color: #FFFFFF;
    border: 1px solid #9FC4BE;
    font-weight: 600;
}
QPushButton#HeroGhost:hover { background: #3E6F69; border-color: #C7E0DB; }
QPushButton#HeroGhost:pressed { background: #345E59; border-color: #C7E0DB; }
QPushButton#HeroGhost:focus { border: 2px solid #F8FFD4; }
QPushButton#HeroGhost:disabled {
    background: #4A7C76; border-color: #739D97; color: #D9E9E5;
}

QPushButton#Chip {
    padding: 3px 8px;
    background: #FFFFFF;
    border: 1px solid #E9E3DA;
    border-radius: 6px;
    color: #2F3B37;
    font-weight: 500;
    font-size: 12px;
}
QPushButton#Chip:hover { background: #FBF8F3; border-color: #D4CBC0; }
QPushButton#Chip:pressed { background: #F3EDE6; }
QPushButton#Chip:focus { border: 1px solid #3E6F69; }
QPushButton#Chip:disabled {
    background: #F8F5F0; color: #A5B0AC; border-color: #EEE9E2;
}

QPushButton#Danger {
    color: #8A3C33;
    background: #FFF0ED;
    border: 1px solid #F3C9BE;
    font-weight: 600;
}
QPushButton#Danger:hover { background: #FFE3DE; border-color: #E8B4A8; }
QPushButton#Danger:pressed { background: #F9D5CD; }
QPushButton#Danger:focus { border: 1px solid #8A3C33; }
QPushButton#Danger:disabled {
    color: #B7A6A2; background: #FDF9F7; border-color: #F1E7E2;
}

QPushButton#Link {
    border: none;
    background: transparent;
    color: #3E6F69;
    padding: 3px 5px;
    font-weight: 500;
}
QPushButton#Link:hover { color: #2F5D55; text-decoration: underline; }
QPushButton#Link:focus { border: 1px solid #6B9E9A; border-radius: 6px; }
QPushButton#Link:disabled { color: #A5B0AC; }

QFrame#Banner QLabel#BannerText { font-size: 12px; }
QFrame#Banner QPushButton#BannerAction {
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 12px;
    font-weight: 500;
    background: #FFFFFF;
}

QListWidget {
    border: 1px solid #ECE8E2;
    border-radius: 10px;
    background: #FFFFFF;
    padding: 3px;
    outline: 0;
}
QListWidget#ResultList {
    background: #F2FBF8;
    border: 1px solid #D8ECE6;
}
QListWidget#EpisodeList {
    background: #FBFEEF;
    border: 1px solid #E7EFCF;
}
QListWidget:disabled { background: #F7F5F1; }
QListWidget#ResultList:disabled { background: #EFF8F5; }
QListWidget#EpisodeList:disabled { background: #F6F9E8; }
QListWidget::item { padding: 0px; border: none; }

QProgressBar {
    border: none;
    border-radius: 7px;
    background: #ECE8E2;
    height: 18px;
    text-align: center;
    color: #24302E;
    font-size: 11px;
    font-weight: 500;
    padding: 0px;
}
QProgressBar::chunk {
    border-radius: 7px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6B9E9A, stop:1 #3E6F69);
}
QProgressBar#BusyBar { height: 4px; background: #DDEBE6; border-radius: 2px; }
QProgressBar#BusyBar::chunk { border-radius: 2px; background: #4F7F79; }

QScrollBar:vertical {
    width: 8px;
    background: transparent;
    margin: 2px 2px 2px 0;
}
QScrollBar::handle:vertical {
    background: #C9D8D2;
    border-radius: 3px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover { background: #9FBAB3; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

QMenuBar {
    background: #FEF9F6;
    border-bottom: 1px solid #ECE8E2;
    padding: 1px 8px;
}
QMenuBar::item {
    padding: 5px 9px;
    background: transparent;
    border-radius: 6px;
}
QMenuBar::item:selected { background: #F3EFE9; }
QMenu {
    background: #FFFFFF;
    border: 1px solid #E7E2DB;
    padding: 4px;
}
QMenu::item { padding: 5px 22px 5px 14px; border-radius: 5px; }
QMenu::item:selected { background: #E8FAF6; }
QMenu::separator { height: 1px; background: #F0ECE6; margin: 4px 8px; }

QToolTip {
    background: #24302E;
    color: #FFFFFF;
    border: none;
    padding: 5px 8px;
}
QSplitter::handle { background: transparent; }
QSplitter::handle:horizontal { width: 8px; }
"""

BANNER_OK_STYLE = """
QFrame#Banner { background: #EAF8F3; border: 1px solid #BFE3D5; border-radius: 9px; }
QFrame#Banner QLabel#BannerText { color: #235E4D; }
QFrame#Banner QPushButton#BannerAction {
    color: #235E4D; border: 1px solid #BFE3D5; background: #FFFFFF;
}
QFrame#Banner QPushButton#BannerAction:hover { background: #DFF3EB; }
"""

BANNER_ERR_STYLE = """
QFrame#Banner { background: #FFF0ED; border: 1px solid #F3C9BE; border-radius: 9px; }
QFrame#Banner QLabel#BannerText { color: #8A3C33; }
QFrame#Banner QPushButton#BannerAction {
    color: #8A3C33; border: 1px solid #F3C9BE; background: #FFFFFF;
}
QFrame#Banner QPushButton#BannerAction:hover { background: #FFE3DE; }
"""
