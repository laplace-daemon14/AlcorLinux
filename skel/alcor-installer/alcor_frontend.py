import sys
import os
import re
import shlex
import subprocess
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QRadioButton, QCheckBox, QLabel, QScrollArea,
                             QPushButton, QStackedWidget, QGridLayout,
                             QMessageBox, QComboBox,
                             QLineEdit, QProgressDialog, QSizePolicy, QFrame,
                             QToolButton, QTabWidget, QFileDialog)
from PyQt6.QtCore import Qt, QSize, QTimer, QSignalBlocker, QUrl
from PyQt6.QtGui import QPixmap, QIcon, QDesktopServices


class AlcorFrontend(QWidget):
    def __init__(self):
        super().__init__()
        self.pentest_boxes = {}
        self.daily_boxes = {}
        self.expert_boxes = {}
        self.expert_package_groups = {}
        self.expert_package_widgets = []
        self.expert_package_widget_boxes = {}
        self.built_expert_package_profiles = set()
        self.tool_entries = []
        self.tool_groups = set()
        self.category_expanded = {}
        self.category_toggle_buttons = {}
        self.category_grids = {}
        self.category_meta_by_storage = {}
        self.category_meta_by_group = {}
        self.community_install_targets = {}
        self.community_tool_widgets = {}
        self.gpu_scan_completed = False
        self.gpu_devices = []
        self.gpu_plan = []
        self.logo_dir = os.path.dirname(os.path.abspath(__file__))
        default_selection_file = f"/tmp/alcor_selection_{os.getuid()}.txt"
        self.selection_file = os.environ.get("ALCOR_SELECTION_FILE", default_selection_file)
        self.package_count_timer = QTimer(self)
        self.package_count_timer.setSingleShot(True)
        self.package_count_timer.setInterval(45)
        self.package_count_timer.timeout.connect(self.refresh_package_count)
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(90)
        self.search_timer.timeout.connect(lambda: self.filter_tools(self.tool_search.text()))
        self.initUI()

    def initUI(self):
        self.setWindowTitle('Alcor GNU/Linux Installer')
        screen = QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            target_width = min(1560, max(960, int(available.width() * 0.94)))
            target_height = min(1100, max(680, int(available.height() * 0.92)))
            self.resize(min(target_width, available.width()), min(target_height, available.height()))
            self.setMinimumSize(min(900, available.width()), min(640, available.height()))
        else:
            self.resize(1280, 900)
            self.setMinimumSize(900, 640)

        self.setStyleSheet("""
            QWidget { background-color: #f3f5f8; color: #1d2735; font-family: 'Noto Sans', 'Segoe UI', sans-serif; }
            QCheckBox { padding: 5px 4px; color: #354154; spacing: 8px; }
            QCheckBox:hover { color: #17212f; background-color: #edf1f5; border-radius: 4px; }
            QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #aeb8c6; border-radius: 4px; background-color: #ffffff; }
            QCheckBox::indicator:checked { background-color: #d97716; border-color: #bd5f0d; }
            QGroupBox { border: 1px solid #d5dce5; border-radius: 8px; margin-top: 16px; padding: 14px 10px 10px 10px; background-color: #ffffff; }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 7px; color: #a9520b; font-weight: 700; background-color: #f3f5f8; }
            QComboBox, QLineEdit { min-height: 20px; padding: 7px 10px; border: 1px solid #cbd3de; border-radius: 6px; background-color: #ffffff; selection-background-color: #d97716; selection-color: #ffffff; }
            QComboBox:focus, QLineEdit:focus { border-color: #c66b13; }
            QComboBox QAbstractItemView { border: 1px solid #cbd3de; background-color: #ffffff; selection-background-color: #f8eadc; selection-color: #1d2735; }
            QPushButton { padding: 9px 16px; border: 1px solid #cbd3de; border-radius: 6px; background-color: #ffffff; color: #253144; font-weight: 700; }
            QPushButton:hover { border-color: #c66b13; background-color: #fff8f1; }
            QPushButton:disabled { color: #8a94a3; border-color: #d8dee6; background-color: #edf0f4; }
            QScrollArea { border: 1px solid #d5dce5; border-radius: 8px; background-color: #ffffff; }
            QScrollBar:vertical { width: 10px; background: #f3f5f8; margin: 3px; }
            QScrollBar::handle:vertical { background: #c2cad5; border-radius: 4px; min-height: 36px; }
            QScrollBar::handle:vertical:hover { background: #8d99a9; }
            QTabWidget::pane { border: 1px solid #d5dce5; border-radius: 8px; background: #ffffff; top: -1px; }
            QTabBar::tab { color: #536074; background: #e8ecf1; border: 1px solid #d5dce5; border-bottom: none; border-top-left-radius: 6px; border-top-right-radius: 6px; padding: 9px 20px; margin-right: 4px; min-width: 90px; }
            QTabBar::tab:selected { color: #8f4509; background: #ffffff; border-color: #d5dce5; font-weight: 700; }
            QTabBar::tab:hover:!selected { color: #253144; background: #f7f8fa; }
        """)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(18, 10, 18, 10)
        main_layout.setSpacing(7)
        title = QLabel("ALCOR LINUX INSTALLER")
        title.setObjectName("installerTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 23px; font-weight: 800; color: #192536; letter-spacing: 1px; margin-top: 4px;")
        main_layout.addWidget(title)
        subtitle = QLabel("Choose a working profile, review the target, then launch Calamares.")
        subtitle.setObjectName("installerSubtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #687588; font-size: 12px; margin-bottom: 2px;")
        main_layout.addWidget(subtitle)

        theme_row = QHBoxLayout()
        theme_row.addStretch()
        theme_label = QLabel("Appearance")
        theme_label.setObjectName("themeLabel")
        self.theme_selector = QComboBox()
        self.theme_selector.addItem("Light", "light")
        self.theme_selector.addItem("Dark", "dark")
        self.theme_selector.setCurrentIndex(1)
        self.theme_selector.setToolTip("Switch between light and dark appearance")
        self.theme_selector.currentIndexChanged.connect(self.apply_theme)
        theme_row.addWidget(theme_label)
        theme_row.addWidget(self.theme_selector)
        main_layout.addLayout(theme_row)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        setup_page = QWidget()
        setup_layout = QVBoxLayout(setup_page)
        setup_layout.setContentsMargins(10, 8, 10, 8)
        setup_layout.setSpacing(6)
        main_layout.addWidget(self.tabs, 1)

        desktop_card = QFrame()
        desktop_card.setObjectName("desktopSelectionCard")
        desktop_layout = QVBoxLayout(desktop_card)
        desktop_layout.setContentsMargins(14, 10, 14, 10)
        desktop_layout.setSpacing(6)
        desktop_title = QLabel("DESKTOP")
        desktop_title.setObjectName("desktopSelectionTitle")
        desktop_layout.addWidget(desktop_title)
        desktop_choices = QHBoxLayout()
        desktop_choices.setSpacing(12)
        self.desktop_xfce = QCheckBox("XFCE")
        self.desktop_hyprland = QCheckBox("Hyprland")
        self.desktop_none = QCheckBox("No Desktop")
        self.desktop_none.setObjectName("desktopNoneOption")
        self.desktop_none.setMinimumHeight(30)
        self.desktop_none.setToolTip("Boot to TTY.")
        self.desktop_xfce.toggled.connect(lambda checked: self.update_desktop_selection_status(checked, "desktop"))
        self.desktop_hyprland.toggled.connect(lambda checked: self.update_desktop_selection_status(checked, "desktop"))
        self.desktop_none.toggled.connect(lambda checked: self.update_desktop_selection_status(checked, "none"))
        desktop_choices.addWidget(self.desktop_xfce)
        desktop_choices.addWidget(self.desktop_hyprland)
        desktop_choices.addWidget(self.desktop_none)
        desktop_choices.addStretch()
        desktop_layout.addLayout(desktop_choices)

        gpu_panel = QFrame()
        gpu_panel.setObjectName("gpuScanPanel")
        gpu_panel_layout = QVBoxLayout(gpu_panel)
        gpu_panel_layout.setContentsMargins(10, 8, 10, 8)
        gpu_panel_layout.setSpacing(6)
        gpu_controls = QHBoxLayout()
        gpu_controls.setSpacing(10)
        self.gpu_detect_button = QPushButton("Scan graphics hardware")
        self.gpu_detect_button.setObjectName("gpuDetectButton")
        self.gpu_detect_button.setMinimumHeight(34)
        self.gpu_detect_button.setToolTip("Scan PCI display devices. This scan does not install or change any driver.")
        self.gpu_detect_button.clicked.connect(self.detect_gpu_hardware)
        gpu_controls.addWidget(self.gpu_detect_button)
        gpu_controls.addStretch(1)
        self.gpu_install_checkbox = QCheckBox("Install recommended driver(s)")
        self.gpu_install_checkbox.setObjectName("gpuInstallCheckbox")
        self.gpu_install_checkbox.setToolTip("Drivers are installed into the target system only when this box is checked.")
        self.gpu_install_checkbox.setEnabled(False)
        self.gpu_install_checkbox.setVisible(False)
        gpu_controls.addWidget(self.gpu_install_checkbox)
        gpu_panel_layout.addLayout(gpu_controls)
        self.gpu_status_label = QLabel("Graphics hardware has not been scanned.")
        self.gpu_status_label.setObjectName("gpuDetectionStatus")
        self.gpu_status_label.setWordWrap(True)
        self.gpu_status_label.setMinimumHeight(24)
        self.gpu_status_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        gpu_panel_layout.addWidget(self.gpu_status_label)
        desktop_layout.addWidget(gpu_panel)
        setup_layout.addWidget(desktop_card)

        mode_layout = QGridLayout()
        mode_layout.setSpacing(8)
        mode_layout.setColumnStretch(0, 1)
        mode_layout.setColumnStretch(1, 1)
        self.radio_pentest = QRadioButton("  AlcorPentest")
        self.radio_pentest.setObjectName("profilePentest")
        self.radio_pentest.setIcon(QIcon(QPixmap(os.path.join(self.logo_dir, "red_alcor.png"))))
        self.radio_pentest.setIconSize(QSize(34, 34))
        self.radio_pentest.setMinimumSize(230, 54)
        self.radio_pentest.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.radio_pentest.setStyleSheet("""
            QRadioButton { font-size: 14px; font-weight: bold; color: #4a5669; padding: 12px 16px; border: 1px solid #d5dce5; border-radius: 8px; background-color: #ffffff; }
            QRadioButton:checked { color: #ff1e27; border-color: #ff1e27; background-color: #fff3f2; }
        """)
        mode_layout.addWidget(self.radio_pentest, 0, 0)
        self.radio_daily = QRadioButton("  AlcorDaily")
        self.radio_daily.setObjectName("profileDaily")
        self.radio_daily.setIcon(QIcon(QPixmap(os.path.join(self.logo_dir, "blue_alcor.png"))))
        self.radio_daily.setIconSize(QSize(34, 34))
        self.radio_daily.setMinimumSize(230, 54)
        self.radio_daily.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.radio_daily.setStyleSheet("""
            QRadioButton { font-size: 14px; font-weight: bold; color: #4a5669; padding: 12px 16px; border: 1px solid #d5dce5; border-radius: 8px; background-color: #ffffff; }
            QRadioButton:checked { color: #1e77ff; border-color: #1e77ff; background-color: #f1f6ff; }
        """)
        mode_layout.addWidget(self.radio_daily, 0, 1)
        self.radio_carma = QRadioButton("  AlcorCarma")
        self.radio_carma.setObjectName("profileCarma")
        self.radio_carma.setIcon(QIcon(QPixmap(os.path.join(self.logo_dir, "purple_alcor.png"))))
        self.radio_carma.setIconSize(QSize(34, 34))
        self.radio_carma.setMinimumSize(230, 54)
        self.radio_carma.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.radio_carma.setStyleSheet("""
            QRadioButton { font-size: 14px; font-weight: bold; color: #4a5669; padding: 12px 16px; border: 1px solid #d5dce5; border-radius: 8px; background-color: #ffffff; }
            QRadioButton:checked { color: #a61eff; border-color: #a61eff; background-color: #f8f2ff; }
        """)
        mode_layout.addWidget(self.radio_carma, 1, 0)
        self.radio_expert = QRadioButton("  AlcorExpert")
        self.radio_expert.setObjectName("profileExpert")
        self.radio_expert.setIcon(QIcon(QPixmap(os.path.join(self.logo_dir, "expert_alcor.png"))))
        self.radio_expert.setIconSize(QSize(34, 34))
        self.radio_expert.setMinimumSize(230, 54)
        self.radio_expert.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.radio_expert.setStyleSheet("""
            QRadioButton { font-size: 14px; font-weight: bold; color: #4a5669; padding: 12px 16px; border: 1px solid #d5dce5; border-radius: 8px; background-color: #ffffff; }
            QRadioButton:checked { color: #ff9f1c; border-color: #ff9f1c; background-color: #fff7eb; }
        """)
        mode_layout.addWidget(self.radio_expert, 1, 1)
        setup_layout.addLayout(mode_layout)

        self.selection_status = QLabel("Choose a profile to configure your deployment")
        self.selection_status.setObjectName("selectionStatus")
        self.selection_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.selection_status.setStyleSheet("color: #687588; font-size: 12px; padding: 5px;")
        setup_layout.addWidget(self.selection_status)
        package_heading = QLabel("PACKAGE SELECTION")
        package_heading.setObjectName("packageSectionTitle")
        setup_layout.addWidget(package_heading)
        self.tool_search = QLineEdit()
        self.tool_search.setObjectName("packageSearch")
        self.tool_search.setPlaceholderText("Search packages in the selected profile...")
        self.tool_search.setClearButtonEnabled(True)
        self.tool_search.textChanged.connect(self.schedule_tool_filter)
        filter_row = QHBoxLayout()
        filter_label = QLabel("FILTER")
        filter_label.setObjectName("filterLabel")
        filter_row.addWidget(filter_label)
        filter_row.addWidget(self.tool_search, 1)
        setup_layout.addLayout(filter_row)

        package_toolbar = QFrame()
        package_toolbar.setObjectName("packageToolbar")
        package_actions = QHBoxLayout(package_toolbar)
        package_actions.setContentsMargins(12, 7, 12, 7)
        package_actions.setSpacing(8)
        self.package_count_label = QLabel("0 packages selected")
        self.package_count_label.setObjectName("packageCount")
        package_actions.addWidget(self.package_count_label)
        package_actions.addStretch()
        self.select_all_button = QPushButton("Select all")
        self.select_all_button.setObjectName("packageSelectAll")
        self.clear_all_button = QPushButton("Clear all")
        self.clear_all_button.setObjectName("packageClearAll")
        self.select_all_button.setEnabled(False)
        self.clear_all_button.setEnabled(False)
        self.select_all_button.clicked.connect(lambda: self.set_active_packages_selected(True))
        self.clear_all_button.clicked.connect(lambda: self.set_active_packages_selected(False))
        package_actions.addWidget(self.select_all_button)
        package_actions.addWidget(self.clear_all_button)
        setup_layout.addWidget(package_toolbar)

        self.radio_pentest.toggled.connect(self.switch_panel)
        self.radio_daily.toggled.connect(self.switch_panel)
        self.radio_carma.toggled.connect(self.switch_panel)
        self.radio_expert.toggled.connect(self.switch_panel)
        self.stack = QStackedWidget()
        self.stack.setObjectName("packageStack")
        self.stack.setMinimumHeight(150)
        self.page_empty = QLabel("Select a deployment profile to get started.")
        self.page_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_empty.setStyleSheet("color: #687588; font-style: italic; font-size: 14px;")
        self.page_pentest = self.init_pentest_ui()
        self.page_daily = self.init_daily_ui()
        self.page_carma = self.init_carma_ui()
        self.page_expert = self.init_expert_ui()
        self.stack.addWidget(self.page_empty)
        self.stack.addWidget(self.page_pentest)
        self.stack.addWidget(self.page_daily)
        self.stack.addWidget(self.page_carma)
        self.stack.addWidget(self.page_expert)
        setup_layout.addWidget(self.stack, 1)

        self.tabs.addTab(setup_page, "Installer")
        self.tabs.addTab(self.init_alcorland_ui(), "AlcorLand")
        self.tabs.addTab(self.init_community_ui(), "Community")
        self.tabs.addTab(self.init_laplace_tools_ui(), "LaplaceTools")
        self.tabs.addTab(self.init_help_ui(), "Help")

        self.action_bar = QFrame()
        self.action_bar.setObjectName("installerActionBar")
        action_layout = QHBoxLayout(self.action_bar)
        action_layout.setContentsMargins(12, 9, 12, 9)
        action_layout.setSpacing(8)
        action_caption = QLabel("PROFILE")
        action_caption.setObjectName("actionBarCaption")
        action_layout.addWidget(action_caption)
        self.btn_import_profile = QPushButton("Import profile")
        self.btn_import_profile.setObjectName("profileImportButton")
        self.btn_import_profile.clicked.connect(self.import_profile)
        action_layout.addWidget(self.btn_import_profile)
        self.btn_save_profile = QPushButton("Save profile")
        self.btn_save_profile.setObjectName("profileSaveButton")
        self.btn_save_profile.clicked.connect(self.save_profile)
        action_layout.addWidget(self.btn_save_profile)
        self.btn_export_profile = QPushButton("Export profile")
        self.btn_export_profile.setObjectName("profileExportButton")
        self.btn_export_profile.clicked.connect(self.export_profile)
        action_layout.addWidget(self.btn_export_profile)
        action_layout.addStretch(1)
        self.btn_launch = QPushButton("INITIALIZE CALAMARES ENGINE")
        self.btn_launch.setObjectName("primaryAction")
        self.btn_launch.setMinimumHeight(40)
        self.btn_launch.clicked.connect(self.save_and_launch)
        action_layout.addWidget(self.btn_launch)
        main_layout.addWidget(self.action_bar)
        self.tabs.currentChanged.connect(lambda index: self.action_bar.setVisible(index == 0))
        self.setLayout(main_layout)
        self.stack.setCurrentIndex(0)
        self.apply_theme()

    def init_alcorland_ui(self):
        scroll = QScrollArea()
        scroll.setObjectName("alcorLandScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)
        hero = QFrame()
        hero.setObjectName("alcorLandHero")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(20, 18, 20, 18)
        hero_layout.setSpacing(8)
        logo = QLabel()
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_path = os.path.join(self.logo_dir, "blue_alcor.png")
        logo_pixmap = QPixmap(logo_path)
        if not logo_pixmap.isNull():
            logo.setPixmap(logo_pixmap.scaled(QSize(112, 112), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            logo.setText("ALCOR DAILY")
        hero_layout.addWidget(logo)
        title = QLabel("ALCORLAND")
        title.setObjectName("alcorLandTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_layout.addWidget(title)
        intro = QLabel("The desktop identity and integration layer for Alcor GNU/Linux.")
        intro.setObjectName("alcorLandIntro")
        intro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        intro.setWordWrap(True)
        hero_layout.addWidget(intro)
        layout.addWidget(hero)
        features = [
            ("01", "Profile themes", "Pentest, Daily and Hybrid desktop identities."),
            ("02", "Waybar, Wofi & Kitty", "A consistent panel, launcher and terminal setup."),
            ("03", "Wallpaper control", "Hyprpaper integration and profile wallpapers."),
            ("04", "VibePanel", "A central place for desktop controls."),
            ("05", "Monitor persistence", "Per-user display configuration."),
            ("06", "Recovery & diagnostics", "Theme management, diagnostics and UI restart tools."),
        ]
        for number, heading, body in features:
            card = QFrame()
            card.setObjectName("alcorLandFeature")
            row = QHBoxLayout(card)
            row.setContentsMargins(14, 11, 14, 11)
            marker = QLabel(number)
            marker.setObjectName("alcorLandFeatureNumber")
            marker.setFixedWidth(30)
            row.addWidget(marker)
            text_column = QVBoxLayout()
            text_column.setSpacing(3)
            feature_title = QLabel(heading)
            feature_title.setObjectName("alcorLandFeatureTitle")
            feature_body = QLabel(body)
            feature_body.setObjectName("alcorLandFeatureBody")
            feature_body.setWordWrap(True)
            text_column.addWidget(feature_title)
            text_column.addWidget(feature_body)
            row.addLayout(text_column, 1)
            layout.addWidget(card)
        notice = QFrame()
        notice.setObjectName("alcorLandNotice")
        notice_layout = QVBoxLayout(notice)
        notice_layout.setContentsMargins(14, 12, 14, 12)
        notice_title = QLabel("INSTALLATION NOTE")
        notice_title.setObjectName("alcorLandFeatureTitle")
        notice_body = QLabel("AlcorLand is designed for the Hyprland desktop session. Select Hyprland in the Installer tab to install its desktop dependencies. Monitor settings are stored per user; hardware-specific output names are not embedded in the ISO.")
        notice_body.setObjectName("alcorLandFeatureBody")
        notice_body.setWordWrap(True)
        notice_layout.addWidget(notice_title)
        notice_layout.addWidget(notice_body)
        layout.addWidget(notice)
        github = QPushButton("Open AlcorLand on GitHub")
        github.setCursor(Qt.CursorShape.PointingHandCursor)
        github.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://github.com/laplace-daemon14/AlcorLand")))
        layout.addWidget(github, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch(1)
        scroll.setWidget(page)
        return scroll

    def init_laplace_tools_ui(self):
        scroll = QScrollArea()
        scroll.setObjectName("laplaceToolsScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)
        heading = QLabel("LAPLACE TOOLS")
        heading.setObjectName("laplaceToolsTitle")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(heading)
        intro = QLabel("Small utilities built for development, system administration and the Alcor ecosystem.")
        intro.setObjectName("laplaceToolsIntro")
        intro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        owner_card = QFrame()
        owner_card.setObjectName("laplaceToolsHero")
        owner_layout = QVBoxLayout(owner_card)
        owner_layout.setContentsMargins(18, 16, 18, 16)
        owner_layout.setSpacing(7)
        owner_label = QLabel("LAPLACE  /  PROJECTS")
        owner_label.setObjectName("laplaceToolsOwner")
        owner_layout.addWidget(owner_label)
        owner_description = QLabel("A collection of standalone tools maintained alongside Alcor. Each release will include its purpose, usage notes and source location.")
        owner_description.setObjectName("laplaceToolsBody")
        owner_description.setWordWrap(True)
        owner_layout.addWidget(owner_description)
        layout.addWidget(owner_card)
        empty_state = QFrame()
        empty_state.setObjectName("laplaceToolsEmpty")
        empty_layout = QVBoxLayout(empty_state)
        empty_layout.setContentsMargins(18, 18, 18, 18)
        empty_layout.setSpacing(6)
        empty_title = QLabel("MORE TOOLS ARE ON THE WAY")
        empty_title.setObjectName("laplaceToolsEmptyTitle")
        empty_layout.addWidget(empty_title)
        empty_description = QLabel("No additional tools are published here yet. Completed utilities will appear in this section.")
        empty_description.setObjectName("laplaceToolsBody")
        empty_description.setWordWrap(True)
        empty_layout.addWidget(empty_description)
        layout.addWidget(empty_state)
        layout.addStretch(1)
        scroll.setWidget(page)
        return scroll

    def init_help_ui(self):
        scroll = QScrollArea()
        scroll.setObjectName("helpScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        heading = QLabel("QUICK GUIDE")
        heading.setObjectName("helpPageTitle")
        layout.addWidget(heading)
        intro = QLabel("The essentials for choosing a profile and installing Alcor.")
        intro.setObjectName("helpPageIntro")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        topics = [
            ("1. Installation", "Choose a profile, select a desktop mode, review packages and press INITIALIZE CALAMARES ENGINE. Disk and partition changes are made inside Calamares."),
            ("2. Profiles", "Pentest focuses on security tools. Daily provides a general desktop with CachyOS BORE. Carma combines the Daily Host with the Algol security environment. Expert exposes the kernel and package choices."),
            ("3. Desktop modes", "XFCE, Hyprland or both install a graphical session with LightDM. No Desktop installs no desktop session or display manager and boots to a text login on TTY."),
            ("4. Packages and first boot", "Daily installs its selected packages during setup. Pentest, Carma and Expert use the Host/Algol package flow; Alcor Firstboot completes the remaining setup after the first start."),
            ("5. Before installing", "GPU scanning only detects hardware. Driver installation is optional. Back up important files and carefully check the destination disk, partitions and formatting choices in Calamares."),
        ]
        for topic_title, body in topics:
            card = QFrame()
            card.setObjectName("helpTopicCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(10, 7, 10, 7)
            card_layout.setSpacing(4)
            topic_toggle = QToolButton()
            topic_toggle.setObjectName("helpTopicToggle")
            topic_toggle.setText(topic_title)
            topic_toggle.setCheckable(True)
            topic_toggle.setChecked(False)
            topic_toggle.setArrowType(Qt.ArrowType.RightArrow)
            topic_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            topic_body = QLabel(body)
            topic_body.setObjectName("helpTopicBody")
            topic_body.setWordWrap(True)
            topic_body.setVisible(False)
            topic_toggle.toggled.connect(lambda expanded, label=topic_body, button=topic_toggle: (label.setVisible(expanded), button.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)))
            card_layout.addWidget(topic_toggle)
            card_layout.addWidget(topic_body)
            layout.addWidget(card)
        layout.addStretch(1)
        scroll.setWidget(page)
        return scroll

    def apply_theme(self, _index=None):
        palettes = {
            "light": {
                "window": "#eef1f5", "surface": "#ffffff", "soft": "#e6ebf1",
                "input": "#f9fafc", "text": "#172334", "muted": "#657386",
                "border": "#d2dbe6", "hover": "#edf3fa", "accent": "#c66b13",
                "selection": "#f7ebdd", "on_accent": "#ffffff",
                "panel": "#f5f7fa", "item": "#f8fafc"
            },
            "dark": {
                "window": "#070b11", "surface": "#0e151f", "soft": "#151f2b",
                "input": "#0b121b", "text": "#e8edf5", "muted": "#a1adbc",
                "border": "#29384a", "hover": "#192637", "accent": "#ff9f1c",
                "selection": "#1c2837", "on_accent": "#17120a",
                "panel": "#101925", "item": "#0d141e"
            },
        }
        colors = palettes.get(self.theme_selector.currentData(), palettes["dark"])
        accent = getattr(self, "profile_accent", colors["accent"])
        for widget in self.findChildren(QWidget):
            widget.setStyleSheet("")
        self.setStyleSheet(f"""
            QWidget {{ background-color: {colors['window']}; color: {colors['text']}; font-family: 'Noto Sans', 'Segoe UI', sans-serif; font-size: 12px; }}
            QLabel {{ background: transparent; }}
            QLabel#installerTitle {{ font-size: 22px; font-weight: 850; letter-spacing: 1px; }}
            QLabel#installerSubtitle, QLabel#selectionStatus, QLabel#themeLabel {{ color: {colors['muted']}; }}
            QLabel#filterLabel, QLabel#packageSectionTitle {{ color: {colors['muted']}; font-size: 10px; font-weight: 900; letter-spacing: 1.2px; }}
            QLabel#packageCount {{ color: {colors['text']}; font-size: 12px; font-weight: 800; }}
            QLabel#categoryTitle {{ color: {accent}; font-size: 12px; font-weight: 800; }}
            QLabel#categoryCount {{ color: {colors['muted']}; font-size: 9px; font-weight: 800; letter-spacing: .8px; }}
            QLineEdit, QComboBox {{ color: {colors['text']}; background: {colors['input']}; border: 1px solid {colors['border']}; border-radius: 7px; padding: 8px 11px; min-height: 20px; selection-background-color: {accent}; selection-color: {colors['on_accent']}; }}
            QLineEdit:focus, QComboBox:focus {{ border-color: {accent}; }}
            QComboBox QAbstractItemView {{ color: {colors['text']}; background: {colors['surface']}; selection-background-color: {colors['selection']}; selection-color: {colors['text']}; }}
            QRadioButton {{ color: {colors['muted']}; background: {colors['surface']}; border: 1px solid {colors['border']}; border-radius: 8px; padding: 8px 12px; font-size: 13px; font-weight: 800; }}
            QRadioButton:checked {{ color: {accent}; border-color: {accent}; background: {colors['selection']}; }}
            QCheckBox {{ color: {colors['text']}; spacing: 9px; padding: 5px 8px; border-radius: 5px; }}
            QCheckBox:hover {{ background: {colors['hover']}; }}
            QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {colors['border']}; border-radius: 5px; background: {colors['surface']}; }}
            QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent}; }}
            QPushButton {{ color: {colors['text']}; background: {colors['surface']}; border: 1px solid {colors['border']}; border-radius: 7px; padding: 8px 13px; font-weight: 700; }}
            QPushButton:hover {{ border-color: {accent}; background: {colors['hover']}; }}
            QPushButton:disabled {{ color: {colors['muted']}; background: {colors['soft']}; }}
            QPushButton#primaryAction {{ color: {colors['on_accent']}; background: {accent}; border-color: {accent}; padding: 10px 22px; font-size: 13px; }}
            QPushButton#primaryAction:hover {{ background: {accent}; }}
            QToolButton {{ color: {colors['muted']}; background: transparent; border: 1px solid {colors['border']}; border-radius: 6px; padding: 5px 9px; }}
            QToolButton:hover {{ color: {colors['text']}; border-color: {accent}; background: {colors['hover']}; }}
            QFrame#packageToolbar {{ background: {colors['panel']}; border: 1px solid {colors['border']}; border-radius: 8px; }}
            QFrame#installerActionBar {{ background: {colors['panel']}; border: 1px solid {colors['border']}; border-radius: 9px; }}
            QLabel#actionBarCaption {{ color: {colors['muted']}; font-size: 10px; font-weight: 900; letter-spacing: 1px; padding: 0 5px; }}
            QPushButton#profileImportButton, QPushButton#profileSaveButton, QPushButton#profileExportButton {{ min-height: 34px; padding: 7px 12px; }}
            QFrame#gpuScanPanel {{ background: {colors['panel']}; border: 1px solid {colors['border']}; border-radius: 7px; }}
            QLabel#gpuDetectionStatus {{ color: {colors['muted']}; font-size: 11px; padding: 2px 3px; }}
            QFrame#desktopSelectionCard {{ background: {colors['surface']}; border: 1px solid {colors['border']}; border-radius: 9px; }}
            QCheckBox#desktopNoneOption {{ color: {colors['text']}; font-size: 12px; font-weight: 800; padding: 4px 5px; spacing: 8px; }}
            QFrame#packageCategory {{ background: {colors['panel']}; border: 1px solid {colors['border']}; border-left: 3px solid {accent}; border-radius: 8px; }}
            QWidget#packageItemsGrid {{ background: {colors['item']}; border-radius: 6px; }}
            QCheckBox#packageItem {{ min-height: 30px; padding: 4px 8px; }}
            QScrollArea {{ background: {colors['window']}; border: none; }}
            QScrollArea QWidget#qt_scrollarea_viewport {{ background: {colors['window']}; }}
            QScrollBar:vertical {{ width: 11px; background: {colors['window']}; margin: 3px; }}
            QScrollBar::handle:vertical {{ background: {colors['border']}; border-radius: 5px; min-height: 38px; }}
            QScrollBar::handle:vertical:hover {{ background: {colors['muted']}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            QTabWidget::pane {{ border: 1px solid {colors['border']}; border-radius: 8px; background: {colors['surface']}; top: -1px; }}
            QTabBar::tab {{ color: {colors['muted']}; background: {colors['soft']}; border: 1px solid {colors['border']}; border-bottom: none; border-top-left-radius: 7px; border-top-right-radius: 7px; padding: 9px 17px; margin-right: 4px; min-width: 84px; }}
            QTabBar::tab:selected {{ color: {accent}; background: {colors['surface']}; font-weight: 800; }}
            QTabBar::tab:hover:!selected {{ color: {colors['text']}; background: {colors['hover']}; }}
            QLabel#helpPageTitle, QLabel#laplaceToolsTitle, QLabel#communityPageTitle {{ color: {colors['text']}; font-size: 21px; font-weight: 900; letter-spacing: 1px; }}
            QLabel#helpPageIntro, QLabel#laplaceToolsIntro, QLabel#communityPageIntro {{ color: {colors['muted']}; font-size: 12px; }}
            QFrame#helpTopicCard, QFrame#laplaceToolsHero, QFrame#laplaceToolsEmpty, QFrame#communityContributionCard, QFrame#communityToolCard {{ background: {colors['surface']}; border: 1px solid {colors['border']}; border-radius: 9px; }}
            QToolButton#helpTopicToggle {{ text-align: left; font-size: 12px; font-weight: 800; border: none; padding: 8px 6px; color: {colors['text']}; }}
            QLabel#helpTopicBody {{ color: {colors['text']}; font-size: 12px; line-height: 1.4; padding: 5px 8px 9px; }}
            QLabel#laplaceToolsOwner {{ color: #b59aff; font-size: 11px; font-weight: 900; letter-spacing: 1px; }}
            QFrame#alcorLandHero {{ background: {colors['surface']}; border: 1px solid {colors['border']}; border-radius: 10px; }}
            QLabel#alcorLandTitle {{ color: #65b3f0; font-size: 22px; font-weight: 900; letter-spacing: 1.2px; }}
            QLabel#alcorLandIntro {{ color: {colors['muted']}; font-size: 12px; }}
            QFrame#alcorLandFeature, QFrame#alcorLandNotice {{ background: {colors['surface']}; border: 1px solid {colors['border']}; border-radius: 8px; }}
            QLabel#alcorLandFeatureNumber {{ color: #3e8ccb; font-size: 12px; font-weight: 900; }}
            QLabel#alcorLandFeatureTitle {{ color: {colors['text']}; font-size: 12px; font-weight: 800; }}
            QLabel#alcorLandFeatureBody {{ color: {colors['muted']}; font-size: 11px; }}
            QToolButton#communitySecurityTitle {{ color: #e9a24b; border: none; padding: 2px; font-weight: 900; text-align: left; }}
            QLabel#communityProjectsTitle {{ color: {accent}; font-size: 12px; font-weight: 900; letter-spacing: 1px; }}
            QFrame#communityProjectsPanel {{ background: transparent; border: none; }}
            QLabel#communityLogoFallback {{ color: {colors['muted']}; border: 1px dashed {colors['border']}; border-radius: 8px; }}
            QCheckBox#communityToolCheck {{ color: {colors['text']}; font-size: 15px; font-weight: 800; }}
            QLabel#laplaceToolsBody {{ color: {colors['text']}; font-size: 12px; }}
            QFrame#laplaceToolsHero {{ border-left: 4px solid #9876ed; }}
            QFrame#laplaceToolsEmpty {{ background: {colors['panel']}; border-style: dashed; }}
            QLabel#laplaceToolsEmptyTitle {{ color: {colors['text']}; font-weight: 900; font-size: 14px; }}
            QFrame#communitySecurityNotice {{ background: {colors['selection']}; border: 1px solid {colors['border']}; border-left: 4px solid #d97716; border-radius: 8px; }}
            QLabel#communitySecurityTitle {{ color: #e9a24b; font-size: 11px; font-weight: 900; }}
            QLabel#communitySecurityBody {{ color: {colors['text']}; font-size: 11px; }}
            QFrame#communityToolCard {{ background: {colors['panel']}; }}
            QLabel#communityExternalProjectTitle {{ color: {colors['text']}; font-size: 17px; font-weight: 900; }}
            QLabel#communityManualReviewBadge {{ color: #ffd7a6; background: #38291a; border: 1px solid #76502a; border-radius: 5px; padding: 5px 8px; font-size: 9px; font-weight: 900; }}
            QLabel#communityToolDescription {{ color: {accent}; font-size: 12px; font-weight: 700; }}
            QLabel#communityReadme {{ color: {colors['text']}; background: {colors['item']}; border: 1px solid {colors['border']}; border-radius: 7px; padding: 12px; }}
            QLabel#communityInstallTarget {{ color: {accent}; font-weight: 800; padding: 4px; }}
            QPushButton#communityRepoButton {{ color: {colors['on_accent']}; background: {accent}; border-color: {accent}; text-align: left; }}
            QPushButton#communityDiscordButton {{ color: #ffffff; background: #5865F2; border-color: #5865F2; padding: 10px 18px; }}
            QPushButton#communityDiscordButton:hover {{ background: #4752C4; border-color: #4752C4; }}
            QLabel#communityContributionText {{ color: {colors['text']}; font-size: 14px; font-weight: 800; }}
            QLabel#communityContributionHint {{ color: {colors['muted']}; }}
        """)

    def update_dynamic_styles(self, color_code):
        self.profile_accent = color_code
        self.apply_theme()

    def switch_panel(self):
        if self.radio_pentest.isChecked():
            self.stack.setCurrentIndex(1)
            self.update_dynamic_styles("#ff1e27")
            self.selection_status.setText("AlcorPentest selected - security toolkit and assessment utilities")
        elif self.radio_daily.isChecked():
            self.stack.setCurrentIndex(2)
            self.update_dynamic_styles("#1e77ff")
            self.selection_status.setText("AlcorDaily selected - desktop, gaming, work and media tools")
        elif self.radio_carma.isChecked():
            self.stack.setCurrentIndex(3)
            self.update_dynamic_styles("#a61eff")
            self.selection_status.setText("AlcorCarma selected - combined security and daily environment")
        elif self.radio_expert.isChecked():
            self.stack.setCurrentIndex(4)
            self.update_expert_kernel_style()
            self.selection_status.setText("AlcorExpert selected - choose your kernel and advanced toolset")
        self.update_community_target_availability()
        self.update_package_selection_actions()
        self.filter_tools(self.tool_search.text())
        self.update_package_count()

    def update_community_target_availability(self):
        """Drop stale Algol choices and clear their UI when Daily is selected."""
        if not hasattr(self, "community_install_targets"):
            return
        profile, _kernel, _groups = self.active_profile()
        if profile != "daily":
            return
        algol_packages = [name for name, target in self.community_install_targets.items() if target == "algol"]
        for package in algol_packages:
            self.community_install_targets.pop(package, None)
            widgets = self.community_tool_widgets.get(package, {})
            checkbox = widgets.get("checkbox")
            details_toggle = widgets.get("details_toggle")
            target_label = widgets.get("target_label")
            if checkbox is not None:
                checkbox.blockSignals(True)
                checkbox.setChecked(False)
                checkbox.blockSignals(False)
            if details_toggle is not None:
                details_toggle.setChecked(False)
            if target_label is not None:
                target_label.hide()

    def update_expert_kernel_style(self, _index=None):
        kernel_colors = {
            "linux": "#ff9f1c", "linux-lts": "#5ba7ff", "linux-zen": "#38d996",
            "linux-hardened": "#ff5c5c", "linux-cachyos": "#a61eff",
            "linux-cachyos-bore": "#d16bff",
        }
        color = kernel_colors.get(self.expert_kernel.currentData(), "#ff9f1c")
        if self.radio_expert.isChecked():
            self.update_dynamic_styles(color)
            self.update_expert_summary()

    def create_master_group(self, title, tools, storage_dict):
        category_icons = {
            "Recon": "⌕", "Web": "◇", "Wireless": "⌁", "Network": "⇄",
            "Password": "▣", "Exploit": "⌘", "Cloud": "☁", "Container": "▤",
            "Forensics": "◈", "Reverse": "↗", "Gaming": "▸", "Media": "♫",
            "Development": "⌘", "Terminal": ">_", "Monitoring": "◉",
            "Hardware": "▦", "Privacy": "◉", "Social": "◎", "Virtualization": "▧"
        }
        icon = next((value for key, value in category_icons.items() if key in title), "•")
        box = QFrame()
        box.setObjectName("packageCategory")
        box_lay = QVBoxLayout(box)
        box_lay.setContentsMargins(12, 9, 12, 9)
        box_lay.setSpacing(7)
        category_header = QHBoxLayout()
        category_header.setSpacing(10)
        category_title = QLabel(f"{icon}  {title}")
        category_title.setObjectName("categoryTitle")
        category_header.addWidget(category_title, 1)
        category_count = QLabel(f"{len(tools)} PACKAGES")
        category_count.setObjectName("categoryCount")
        category_header.addWidget(category_count)
        expand_button = QToolButton()
        expand_button.setObjectName("categoryToggle")
        expand_button.setText("Show packages")
        expand_button.setCheckable(True)
        expand_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        expand_button.setArrowType(Qt.ArrowType.RightArrow)
        category_header.addWidget(expand_button)
        box_lay.addLayout(category_header)
        grid_widget = QWidget()
        grid_widget.setObjectName("packageItemsGrid")
        grid_lay = QGridLayout(grid_widget)
        grid_lay.setContentsMargins(4, 3, 4, 3)
        grid_lay.setHorizontalSpacing(14)
        grid_lay.setVerticalSpacing(3)
        grid_widget.setVisible(False)
        box_lay.addWidget(grid_widget)
        child_boxes = []
        storage_dict[title] = child_boxes
        meta = {"title": title, "tools": list(tools), "selected": [True] * len(tools),
                "storage": child_boxes, "box": box, "grid": grid_widget,
                "layout": grid_lay, "built": False}
        self.category_meta_by_storage[id(child_boxes)] = meta
        self.category_meta_by_group[id(box)] = meta
        self.category_expanded[id(box)] = False
        self.category_toggle_buttons[id(box)] = expand_button
        self.category_grids[id(box)] = grid_widget
        self.tool_groups.add(box)
        expand_button.toggled.connect(lambda expanded, group=box: self.toggle_category(expanded, group))
        return box

    def ensure_category_widgets(self, group):
        meta = self.category_meta_by_group.get(id(group))
        if not meta or meta["built"]:
            return
        for index, tool in enumerate(meta["tools"]):
            checkbox = QCheckBox(tool)
            checkbox.setObjectName("packageItem")
            checkbox.setMinimumHeight(32)
            checkbox.setChecked(meta["selected"][index])
            checkbox.toggled.connect(lambda checked, data=meta, position=index: self.set_category_selection(data, position, checked))
            meta["storage"].append(checkbox)
            self.tool_entries.append((checkbox, meta["box"], meta["grid"]))
            row, column = divmod(index, 2)
            meta["layout"].addWidget(checkbox, row, column)
        meta["built"] = True

    def set_category_selection(self, meta, index, checked):
        meta["selected"][index] = bool(checked)
        self.update_package_count()

    def set_active_packages_selected(self, checked):
        _profile, _kernel, groups = self.active_profile()
        blockers = []
        try:
            for storage in groups.values():
                meta = self.category_meta_by_storage.get(id(storage))
                if meta:
                    meta["selected"] = [bool(checked)] * len(meta["tools"])
                for checkbox in storage:
                    blockers.append(QSignalBlocker(checkbox))
                    checkbox.setChecked(checked)
        finally:
            del blockers
        self.update_package_count()

    def update_package_selection_actions(self, _index=None):
        has_packages = bool(self.active_profile()[2])
        self.select_all_button.setEnabled(has_packages)
        self.clear_all_button.setEnabled(has_packages)

    def toggle_category(self, expanded, group):
        self.category_expanded[id(group)] = expanded
        if expanded:
            self.ensure_category_widgets(group)
        toggle_button = self.category_toggle_buttons[id(group)]
        toggle_button.setText("Hide packages" if expanded else "Show packages")
        toggle_button.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.filter_tools(self.tool_search.text())
        self.update_package_count()

    def schedule_tool_filter(self, _query):
        self.search_timer.start()

    def filter_tools(self, query):
        query = query.strip().lower()
        _profile, _kernel, groups = self.active_profile()
        metas = []
        for storage in groups.values():
            meta = self.category_meta_by_storage.get(id(storage))
            if not meta:
                continue
            if query:
                self.ensure_category_widgets(meta["box"])
            metas.append(meta)
        for meta in metas:
            group = meta["box"]
            group_id = id(group)
            has_matches = False
            if meta["built"]:
                for checkbox in meta["storage"]:
                    matches = not query or query in checkbox.text().lower()
                    checkbox.setVisible(matches)
                    has_matches = has_matches or matches
            else:
                has_matches = bool(meta["tools"])
            group.setVisible(not query or has_matches)
            toggle_button = self.category_toggle_buttons[group_id]
            toggle_button.setEnabled(not query)
            toggle_button.setText("Search results" if query and has_matches else ("Hide packages" if self.category_expanded.get(group_id, False) else "Show packages"))
            meta["grid"].setVisible((bool(query) and has_matches) or self.category_expanded.get(group_id, False))

    def update_package_count(self, _state=None):
        self.package_count_timer.start()

    def refresh_package_count(self):
        selected = self.get_selected_packages()
        count = len(selected)
        label = f"{count} packages selected"
        if self.package_count_label.text() != label:
            self.package_count_label.setText(label)
        if self.radio_expert.isChecked() and hasattr(self, "expert_profile_packages"):
            self.expert_profile_packages.setText(f"{count} selected from this package set")
            self.update_expert_summary()

    def init_pentest_ui(self):
        scroll = QScrollArea()
        scroll.setObjectName("profilePackageScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        widget = QWidget()
        layout = QVBoxLayout(widget)
        sections = {
            "Recon & Information Gathering": ["nmap", "recon-ng", "subfinder", "amass", "theharvester", "masscan", "dnsrecon", "rustscan"],
            "Web Testing & Vulnerability": ["nikto", "burpsuite", "sqlmap", "gobuster", "ffuf", "nuclei", "zaproxy", "whatweb", "wpscan"],
            "Wireless & Network Analysis": ["aircrack-ng", "wifite", "wireshark-qt", "bettercap", "hcxdumptool", "hcxtools", "proxychains-ng", "openvpn"],
            "Password, Exploit & Utility": ["john", "hashcat", "hydra", "metasploit", "responder", "seclists", "wordlists", "enum4linux", "netexec"],
            "Network, Traffic & OSINT": ["tcpdump", "socat", "netcat", "whois", "bind", "smbclient", "bind-tools", "tor"],
            "Cloud & Container Security": ["aws-cli-v2", "kubectl", "trivy", "skopeo", "docker", "podman", "k9s", "yq"],
            "Forensics & Reverse Engineering": ["autopsy", "binwalk", "foremost", "sleuthkit", "volatility3", "yara", "radare2", "ghidra", "strace", "ltrace"],
            "Social Engineering & Privacy": ["set", "evilginx", "mitmproxy", "proxychains-ng", "tor", "torsocks", "macchanger", "hashcat"]
        }
        for sec_title, tools in sections.items():
            layout.addWidget(self.create_master_group(sec_title, tools, self.pentest_boxes))
        scroll.setWidget(widget)
        return scroll

    def init_daily_ui(self):
        scroll = QScrollArea()
        scroll.setObjectName("profilePackageScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        widget = QWidget()
        layout = QVBoxLayout(widget)
        sections = {
            "Gaming (cachyos Kernel Tuned)": ["steam", "lutris", "wine-staging", "gamemode", "mangohud", "prismlauncher"],
            "Digital Workspace & Media": ["vlc", "obs-studio", "discord", "firefox", "chromium", "gimp", "kdenlive", "audacity", "krita"],
            "Productivity & Development": ["git", "neovim", "docker", "docker-compose", "python", "nodejs", "libreoffice-fresh", "gcc", "cmake", "rust", "go", "htop"],
            "Communication & File Tools": ["thunderbird", "filezilla", "qbittorrent", "signal-desktop", "rsync", "rclone", "curl", "wget"],
            "Terminal & System Utilities": ["alacritty", "tmux", "ripgrep", "fd", "bat", "fzf", "tree", "ncdu"],
            "Virtualization & Containers": ["virt-manager", "qemu-desktop", "libvirt", "virt-viewer", "vagrant", "virtualbox"],
            "System Monitoring & Hardware": ["btop", "iotop", "nmon", "lm_sensors", "smartmontools", "nvtop", "sysstat", "pciutils"]
        }
        for sec_title, tools in sections.items():
            layout.addWidget(self.create_master_group(sec_title, tools, self.daily_boxes))
        scroll.setWidget(widget)
        return scroll

    def init_carma_ui(self):
        scroll = QScrollArea()
        scroll.setObjectName("profilePackageScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        widget = QWidget()
        layout = QVBoxLayout(widget)
        self.carma_pentest_boxes = {}
        self.carma_daily_boxes = {}
        info_lbl = QLabel("Hybrid Environment Active: combined security and daily package groups.")
        info_lbl.setStyleSheet("color: #a61eff; font-weight: bold; margin-bottom: 5px;")
        layout.addWidget(info_lbl)
        kernel_info = QLabel("CachyOS Host + Algol security environment • choose one of two Host kernels")
        kernel_info.setStyleSheet("color: #354154; font-weight: bold; padding: 6px;")
        kernel_info.setWordWrap(True)
        layout.addWidget(kernel_info)
        kernel_row = QHBoxLayout()
        kernel_label = QLabel("Host kernel")
        kernel_label.setStyleSheet("font-weight: bold; color: #354154;")
        self.carma_kernel = QComboBox()
        self.carma_kernel.addItem("CachyOS Default", "linux-cachyos")
        self.carma_kernel.addItem("Linux Standard", "linux")
        self.carma_kernel.setMinimumHeight(36)
        self.carma_kernel.setToolTip("Choose the kernel installed on the CachyOS-based Host.")
        kernel_row.addWidget(kernel_label)
        kernel_row.addWidget(self.carma_kernel, 1)
        layout.addLayout(kernel_row)
        sections_p = {
            "Hybrid Suite - Recon": ["nmap", "recon-ng", "subfinder", "amass", "theharvester", "masscan", "dnsrecon", "rustscan"],
            "Hybrid Suite - Web Testing": ["nikto", "burpsuite", "sqlmap", "gobuster", "ffuf", "nuclei", "zaproxy", "whatweb", "wpscan"],
            "Hybrid Suite - Wireless": ["aircrack-ng", "wifite", "wireshark-qt", "bettercap", "hcxdumptool", "hcxtools", "proxychains-ng", "openvpn"],
            "Hybrid Suite - Passwords & Exploits": ["john", "hashcat", "hydra", "metasploit", "responder", "seclists", "wordlists", "enum4linux", "netexec"],
            "Hybrid Suite - Network & OSINT": ["tcpdump", "socat", "netcat", "whois", "bind", "smbclient", "bind-tools", "tor"],
            "Hybrid Suite - Cloud & Containers": ["aws-cli-v2", "kubectl", "trivy", "skopeo", "docker", "podman", "k9s", "yq"],
            "Hybrid Suite - Forensics & RE": ["autopsy", "binwalk", "foremost", "sleuthkit", "volatility3", "yara", "radare2", "ghidra", "strace", "ltrace"],
            "Hybrid Suite - Privacy & Social Testing": ["set", "evilginx", "mitmproxy", "proxychains-ng", "tor", "torsocks", "macchanger", "hashcat"]
        }
        for sec_title, tools in sections_p.items():
            layout.addWidget(self.create_master_group(sec_title, tools, self.carma_pentest_boxes))
        sections_d = {
            "Hybrid Suite - Gaming": ["steam", "lutris", "wine-staging", "gamemode", "mangohud", "prismlauncher"],
            "Hybrid Suite - Workspace & Media": ["vlc", "obs-studio", "discord", "firefox", "chromium", "gimp", "kdenlive", "audacity", "krita"],
            "Hybrid Suite - Development": ["git", "neovim", "docker", "docker-compose", "python", "nodejs", "libreoffice-fresh", "gcc", "cmake", "rust", "go", "htop"],
            "Hybrid Suite - Communication & Files": ["thunderbird", "filezilla", "qbittorrent", "signal-desktop", "rsync", "rclone", "curl", "wget"],
            "Hybrid Suite - Terminal Utilities": ["alacritty", "tmux", "ripgrep", "fd", "bat", "fzf", "tree", "ncdu"],
            "Hybrid Suite - Virtualization": ["virt-manager", "qemu-desktop", "libvirt", "virt-viewer", "podman-compose", "vagrant", "virtualbox"],
            "Hybrid Suite - Monitoring & Hardware": ["btop", "iotop", "nmon", "lm_sensors", "smartmontools", "nvtop", "sysstat", "pciutils"]
        }
        for sec_title, tools in sections_d.items():
            layout.addWidget(self.create_master_group(sec_title, tools, self.carma_daily_boxes))
        scroll.setWidget(widget)
        return scroll

    def init_expert_ui(self):
        scroll = QScrollArea()
        scroll.setObjectName("profilePackageScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        widget = QWidget()
        layout = QVBoxLayout(widget)
        target_layout = QGridLayout()
        target_layout.setColumnStretch(0, 1)
        target_layout.setColumnStretch(1, 1)
        kernel_label = QLabel("Target kernel")
        kernel_label.setStyleSheet("color: #a9520b; font-weight: bold; padding: 6px;")
        self.expert_kernel = QComboBox()
        self.expert_kernel.addItem("Linux Standard", "linux")
        self.expert_kernel.addItem("Linux LTS - Stability", "linux-lts")
        self.expert_kernel.addItem("Linux Zen - Performance", "linux-zen")
        self.expert_kernel.addItem("Linux Hardened - Security", "linux-hardened")
        self.expert_kernel.addItem("CachyOS Default", "linux-cachyos")
        self.expert_kernel.addItem("CachyOS BORE", "linux-cachyos-bore")
        self.expert_kernel.setCurrentIndex(3)
        self.expert_kernel.currentIndexChanged.connect(self.update_expert_kernel_style)
        self.expert_kernel.currentIndexChanged.connect(self.update_expert_summary)
        self.expert_kernel.setMinimumHeight(36)
        firewall_label = QLabel("Firewall (optional)")
        firewall_label.setStyleSheet("color: #a9520b; font-weight: bold; padding: 6px;")
        self.expert_firewall = QComboBox()
        self.expert_firewall.addItem("No firewall", "none")
        self.expert_firewall.addItem("UFW (deny incoming)", "ufw")
        self.expert_firewall.setMinimumHeight(36)
        self.expert_firewall.currentIndexChanged.connect(self.update_expert_flow_cards)
        self.expert_firewall.currentIndexChanged.connect(self.update_expert_summary)
        target_layout.addWidget(kernel_label, 0, 0)
        target_layout.addWidget(firewall_label, 0, 1)
        target_layout.addWidget(self.expert_kernel, 1, 0)
        target_layout.addWidget(self.expert_firewall, 1, 1)
        layout.addLayout(target_layout)

        package_row = QHBoxLayout()
        package_label = QLabel("Expert package profile")
        package_label.setStyleSheet("color: #ffb84d; font-weight: bold; padding: 6px;")
        self.expert_package_profile = QComboBox()
        self.expert_package_profile.addItem("None - no packages", "none")
        self.expert_package_profile.addItem("Pentest package set", "pentest")
        self.expert_package_profile.addItem("Daily package set", "daily")
        self.expert_package_profile.addItem("Carma package set", "carma")
        self.expert_package_profile.currentIndexChanged.connect(lambda _index: self.update_expert_package_groups(self.expert_package_profile.currentData()))
        self.expert_package_profile.currentIndexChanged.connect(self.update_package_count)
        self.expert_package_profile.currentIndexChanged.connect(self.update_package_selection_actions)
        self.expert_package_profile.setMinimumHeight(36)
        self.expert_package_profile.setStyleSheet("""
            QComboBox { color: #253144; background-color: #ffffff; border: 1px solid #cbd3de; border-radius: 6px; padding: 6px 10px; min-width: 260px; }
            QComboBox QAbstractItemView { color: #253144; background-color: #ffffff; selection-background-color: #f8eadc; selection-color: #1d2735; }
        """)
        package_row.addWidget(package_label)
        package_row.addWidget(self.expert_package_profile)
        package_row.addStretch()
        layout.addLayout(package_row)

        self.expert_profile_card = QFrame()
        self.expert_profile_card.setObjectName("expertProfileCard")
        profile_card_layout = QVBoxLayout(self.expert_profile_card)
        profile_card_layout.setContentsMargins(14, 10, 14, 10)
        profile_card_layout.setSpacing(3)
        self.expert_profile_title = QLabel()
        self.expert_profile_title.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.expert_profile_description = QLabel()
        self.expert_profile_description.setWordWrap(True)
        self.expert_profile_description.setStyleSheet("color: #536074; font-size: 12px;")
        self.expert_profile_packages = QLabel()
        self.expert_profile_packages.setStyleSheet("color: #354154; font-size: 12px; font-weight: bold;")
        profile_card_layout.addWidget(self.expert_profile_title)
        profile_card_layout.addWidget(self.expert_profile_description)
        profile_card_layout.addWidget(self.expert_profile_packages)
        layout.addWidget(self.expert_profile_card)

        self.expert_summary_card = QFrame()
        self.expert_summary_card.setObjectName("expertSummaryCard")
        summary_layout = QGridLayout(self.expert_summary_card)
        summary_layout.setContentsMargins(14, 10, 14, 10)
        summary_layout.setHorizontalSpacing(18)
        summary_layout.setVerticalSpacing(3)
        summary_title = QLabel("DEPLOYMENT SUMMARY")
        summary_title.setStyleSheet("color: #a9520b; font-size: 11px; font-weight: bold;")
        self.expert_summary_profile = QLabel()
        self.expert_summary_kernel = QLabel()
        self.expert_summary_packages = QLabel()
        self.expert_summary_target = QLabel("Packages → Host / ALGOL")
        for label in (self.expert_summary_profile, self.expert_summary_kernel, self.expert_summary_packages, self.expert_summary_target):
            label.setStyleSheet("color: #354154; font-size: 12px;")
        summary_layout.addWidget(summary_title, 0, 0, 1, 2)
        summary_layout.addWidget(self.expert_summary_profile, 1, 0)
        summary_layout.addWidget(self.expert_summary_kernel, 1, 1)
        summary_layout.addWidget(self.expert_summary_packages, 2, 0)
        summary_layout.addWidget(self.expert_summary_target, 2, 1)
        layout.addWidget(self.expert_summary_card)

        flow_layout = QHBoxLayout()
        self.expert_host_card = self.create_expert_flow_card("HOST SYSTEM", "Kernel, desktop and disk setup", "#ff9f1c")
        self.expert_algol_card = self.create_expert_flow_card("ALGOL CONTAINER", "Verified security tools and BlackArch packages", "#a61eff")
        flow_layout.addWidget(self.expert_host_card)
        flow_layout.addWidget(self.expert_algol_card)
        layout.addLayout(flow_layout)
        self.expert_ready_label = QLabel()
        self.expert_ready_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.expert_ready_label.setStyleSheet("padding: 8px; font-weight: bold; color: #687588;")
        layout.addWidget(self.expert_ready_label)
        package_info = QLabel("Select or clear individual packages from the chosen profile below.")
        package_info.setWordWrap(True)
        package_info.setStyleSheet("color: #687588; padding: 8px 4px;")
        layout.addWidget(package_info)
        self.expert_package_sources = {
            "pentest": self.pentest_boxes,
            "daily": self.daily_boxes,
            "carma": self.carma_pentest_boxes | self.carma_daily_boxes,
        }
        self.expert_package_container = QWidget()
        self.expert_package_container_layout = QVBoxLayout(self.expert_package_container)
        self.expert_package_container_layout.setContentsMargins(0, 0, 0, 0)
        self.expert_package_container_layout.setSpacing(8)
        layout.addWidget(self.expert_package_container)
        scroll.setWidget(widget)
        self.update_expert_package_groups("none")
        self.update_expert_profile_card("none")
        self.update_expert_summary()
        self.update_expert_flow_cards()
        return scroll

    def create_expert_flow_card(self, title, subtitle, color):
        card = QFrame()
        card.setObjectName("expertFlowCard")
        card.setStyleSheet(f"QFrame#expertFlowCard {{ background-color: #ffffff; border: 1px solid {color}; border-radius: 8px; }}")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 9, 12, 9)
        title_label = QLabel(title)
        title_label.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 12px;")
        subtitle_label = QLabel(subtitle)
        subtitle_label.setWordWrap(True)
        subtitle_label.setStyleSheet("color: #687588; font-size: 11px;")
        detail_label = QLabel()
        detail_label.setWordWrap(True)
        detail_label.setStyleSheet("color: #354154; font-size: 12px;")
        card_layout.addWidget(title_label)
        card_layout.addWidget(subtitle_label)
        card_layout.addWidget(detail_label)
        card.detail_label = detail_label
        return card

    def detect_gpu_hardware(self):
        self.gpu_detect_button.setEnabled(False)
        self.gpu_status_label.setText("Scanning PCI graphics devices...")
        self.gpu_install_checkbox.blockSignals(True)
        self.gpu_install_checkbox.setChecked(False)
        self.gpu_install_checkbox.setVisible(False)
        self.gpu_install_checkbox.setEnabled(False)
        self.gpu_install_checkbox.blockSignals(False)
        self.gpu_scan_completed = False
        self.gpu_devices = []
        self.gpu_plan = []
        QApplication.processEvents()
        try:
            devices_by_address = {}
            lspci_output = ""
            try:
                result = subprocess.run(["lspci", "-Dnn"], capture_output=True, text=True, timeout=10, check=False, env={**os.environ, "LC_ALL": "C"})
                if result.returncode == 0:
                    lspci_output = result.stdout
            except (OSError, subprocess.SubprocessError):
                pass
            display_controller = re.compile(r"\b(?:VGA compatible controller|3D controller|Display controller)\b", re.IGNORECASE)
            pci_id_pattern = re.compile(r"\[([0-9a-fA-F]{4}):([0-9a-fA-F]{4})\]")
            for line in lspci_output.splitlines():
                if not display_controller.search(line):
                    continue
                pci_id = pci_id_pattern.search(line)
                if not pci_id:
                    continue
                address = line.split()[0]
                vendor_id = pci_id.group(1).lower()
                device_id = pci_id.group(2).lower()
                model = line
                class_end = line.find("]: ")
                if class_end >= 0:
                    model = line[class_end + 3:]
                model = re.sub(r"\s+\[[0-9a-fA-F]{4}:[0-9a-fA-F]{4}\].*$", "", model).strip()
                model = re.sub(r"\s+\(rev\s+[0-9a-fA-F]+\)$", "", model).strip()
                devices_by_address[address] = {"address": address, "vendor": vendor_id, "device": device_id,
                                               "model": model or f"PCI graphics device [{vendor_id}:{device_id}]"}
            sysfs_root = "/sys/bus/pci/devices"
            try:
                pci_addresses = sorted(os.listdir(sysfs_root))
            except OSError:
                pci_addresses = []
            vendor_names = {"8086": "Intel", "1002": "AMD", "10de": "NVIDIA"}
            for address in pci_addresses:
                device_path = os.path.join(sysfs_root, address)
                try:
                    with open(os.path.join(device_path, "class"), encoding="ascii") as handle:
                        pci_class = int(handle.read().strip(), 16)
                    if (pci_class >> 16) != 0x03:
                        continue
                    with open(os.path.join(device_path, "vendor"), encoding="ascii") as handle:
                        vendor_id = handle.read().strip().lower().removeprefix("0x")
                    with open(os.path.join(device_path, "device"), encoding="ascii") as handle:
                        device_id = handle.read().strip().lower().removeprefix("0x")
                except (OSError, ValueError):
                    continue
                if address not in devices_by_address:
                    vendor_name = vendor_names.get(vendor_id, "Unknown vendor")
                    devices_by_address[address] = {"address": address, "vendor": vendor_id, "device": device_id,
                                                   "model": f"{vendor_name} graphics [{vendor_id}:{device_id}]"}
            devices = list(devices_by_address.values())
            if not devices:
                self.gpu_scan_completed = True
                self.gpu_status_label.setText("No PCI graphics device was detected. No driver will be installed.")
                return
            plans = []
            unsupported = []
            for device in devices:
                vendor_id = device["vendor"]
                model = device["model"]
                if vendor_id == "8086":
                    if "intel" not in plans:
                        plans.append("intel")
                elif vendor_id == "1002":
                    if "amd" not in plans:
                        plans.append("amd")
                elif vendor_id == "10de":
                    modern_nvidia = re.search(
                        r"\bTU[0-9A-F]{3}[A-Z]?\b|\bGA[0-9A-F]{3}[A-Z]?\b|\bAD[0-9A-F]{3}[A-Z]?\b|\bGB[0-9A-F]{3}[A-Z]?\b|\bGTX\s*16[0-9]{2}\b|\bRTX\s*(?:20|30|40|50)[0-9]{2}\b|\bQuadro\s+RTX\b|\bRTX\s+A[0-9]{3,4}\b|\bRTX\s+PRO\b",
                        model, re.IGNORECASE)
                    if modern_nvidia:
                        if "nvidia_open" not in plans:
                            plans.append("nvidia_open")
                    else:
                        unsupported.append(f"{model}: NVIDIA generation not safely identified")
                else:
                    unsupported.append(f"{model}: no automatic Alcor driver profile")
            self.gpu_devices = devices
            self.gpu_plan = plans
            self.gpu_scan_completed = True
            device_labels = [f"{device['model']} [{device['vendor']}:{device['device']}]" for device in devices]
            device_text = "Detected: " + "  |  ".join(device_labels[:3])
            if len(device_labels) > 3:
                device_text += f"  |  +{len(device_labels) - 3} more"
            driver_names = {
                "intel": "Intel Mesa/Vulkan (mesa, vulkan-intel)",
                "amd": "AMD Mesa/Vulkan (mesa, vulkan-radeon)",
                "nvidia_open": "NVIDIA Open DKMS (nvidia-open-dkms)",
            }
            recommended = [driver_names[plan] for plan in plans if plan in driver_names]
            if recommended:
                summary_lines = [device_text, "Recommended: " + " + ".join(recommended) + "  ·  Installation remains optional."]
                if unsupported:
                    summary_lines.append("Manual review: " + "; ".join(unsupported[:2]))
                self.gpu_status_label.setText("\n".join(summary_lines))
                self.gpu_install_checkbox.setText("Install recommended driver(s)")
                self.gpu_install_checkbox.setEnabled(True)
                self.gpu_install_checkbox.setVisible(True)
            else:
                summary_lines = [device_text, "No safe automatic driver recommendation is available for this hardware."]
                if unsupported:
                    summary_lines.append("Manual review needed: " + "; ".join(unsupported))
                self.gpu_status_label.setText("\n".join(summary_lines))
        except Exception as error:
            self.gpu_scan_completed = False
            self.gpu_devices = []
            self.gpu_plan = []
            self.gpu_status_label.setText(f"GPU detection failed: {error}")
        finally:
            self.gpu_detect_button.setEnabled(True)

    def selected_desktops(self):
        if self.desktop_none.isChecked():
            return ["none"]
        desktops = []
        if self.desktop_xfce.isChecked():
            desktops.append("xfce")
        if self.desktop_hyprland.isChecked():
            desktops.append("hyprland")
        return desktops

    def update_desktop_selection_status(self, checked=False, source=None):
        if source == "none" and checked:
            for checkbox in (self.desktop_xfce, self.desktop_hyprland):
                previous = checkbox.blockSignals(True)
                checkbox.setChecked(False)
                checkbox.blockSignals(previous)
        elif source == "desktop" and checked:
            previous = self.desktop_none.blockSignals(True)
            self.desktop_none.setChecked(False)
            self.desktop_none.blockSignals(previous)
        if hasattr(self, "expert_summary_target"):
            self.update_expert_summary()

    def require_desktop_selection(self):
        if self.selected_desktops():
            return True
        QMessageBox.warning(self, "Desktop Mode Required", "Choose XFCE, Hyprland, or No Desktop.")
        self.desktop_xfce.setFocus()
        return False

    def active_profile(self):
        if self.radio_pentest.isChecked():
            return "pentest", "linux", self.pentest_boxes
        if self.radio_daily.isChecked():
            return "daily", "linux-cachyos", self.daily_boxes
        if self.radio_carma.isChecked():
            groups = {**self.carma_pentest_boxes, **self.carma_daily_boxes}
            return "carma", self.carma_kernel.currentData(), groups
        if self.radio_expert.isChecked():
            package_profile = self.expert_package_profile.currentData()
            groups = {str(id(group)): self.expert_package_widget_boxes[group]
                      for group in self.expert_package_groups.get(package_profile, [])}
            return "expert", self.expert_kernel.currentData(), groups
        return None, None, {}

    def update_expert_package_groups(self, profile_name):
        if profile_name != "none" and profile_name not in self.built_expert_package_profiles:
            source_groups = self.expert_package_sources.get(profile_name, {})
            for title, source_checkboxes in source_groups.items():
                source_meta = self.category_meta_by_storage.get(id(source_checkboxes))
                tools = source_meta["tools"] if source_meta else [checkbox.text() for checkbox in source_checkboxes]
                group_title = f"Expert {profile_name.title()} - {title}"
                group = self.create_master_group(group_title, tools, self.expert_boxes)
                self.expert_package_groups.setdefault(profile_name, []).append(group)
                self.expert_package_widgets.append(group)
                self.expert_package_widget_boxes[group] = self.expert_boxes[group_title]
                self.expert_package_container_layout.addWidget(group)
            self.built_expert_package_profiles.add(profile_name)
        visible_groups = {id(group) for group in self.expert_package_groups.get(profile_name, [])}
        for group in self.expert_package_widgets:
            group.setVisible(id(group) in visible_groups)
        self.update_expert_profile_card(profile_name)

    def update_expert_profile_card(self, profile_name):
        profiles = {
            "none": ("NONE", "Expert settings only; no Algol packages will be installed.", "#6b7280"),
            "pentest": ("PENTEST PACKAGE SET", "Recon, web testing, wireless and offensive security tools.", "#ff1e27"),
            "daily": ("DAILY PACKAGE SET", "Desktop, gaming, media, development and productivity tools.", "#1e77ff"),
            "carma": ("CARMA PACKAGE SET", "The complete Pentest and Daily package collection.", "#a61eff"),
        }
        title, description, color = profiles.get(profile_name, profiles["none"])
        package_count = len(self.get_selected_packages()) if hasattr(self, "expert_package_widgets") else 0
        self.expert_profile_title.setText(title)
        self.expert_profile_title.setStyleSheet(f"font-size: 16px; font-weight: bold; color: {color};")
        self.expert_profile_description.setText(description)
        self.expert_profile_packages.setText(f"{package_count} package{'s' if package_count != 1 else ''} available below")
        self.update_expert_summary()

    def update_expert_summary(self):
        if not hasattr(self, "expert_summary_profile"):
            return
        profile_name = self.expert_package_profile.currentData()
        profile_labels = {"none": "None", "pentest": "Pentest", "daily": "Daily", "carma": "Carma"}
        package_count = len(self.get_selected_packages())
        selected_desktops = self.selected_desktops()
        desktop_label = "TTY only" if selected_desktops == ["none"] else " + ".join(desktop.upper() for desktop in selected_desktops) or "Not selected"
        display_manager_label = "No display manager" if selected_desktops == ["none"] else "LightDM"
        self.expert_summary_profile.setText(f"Profile: Expert + {profile_labels.get(profile_name, 'None')}")
        self.expert_summary_kernel.setText(f"Kernel: {self.expert_kernel.currentData()}")
        firewall = self.expert_firewall.currentData()
        firewall_label = "UFW" if firewall == "ufw" else "Off"
        self.expert_summary_target.setText(f"{desktop_label} + {display_manager_label}  •  Firewall: {firewall_label}")
        self.expert_summary_packages.setText(f"Packages: {package_count} selected")
        self.update_expert_flow_cards()

    def update_expert_flow_cards(self):
        if not hasattr(self, "expert_host_card"):
            return
        kernel = self.expert_kernel.currentData()
        firewall = self.expert_firewall.currentData()
        firewall_label = "UFW (deny incoming)" if firewall == "ufw" else "Off"
        package_profile = self.expert_package_profile.currentData()
        package_count = len(self.get_selected_packages())
        selected_desktops = self.selected_desktops()
        desktop_label = "TTY only" if selected_desktops == ["none"] else " + ".join(desktop.upper() for desktop in selected_desktops) or "Not selected"
        display_manager_label = "None (TTY)" if selected_desktops == ["none"] else "LightDM"
        self.expert_host_card.detail_label.setText(
            f"Kernel: {kernel}\nDesktop sessions: {desktop_label}\nDisplay manager: {display_manager_label}\nFirewall: {firewall_label}\nFilesystem and bootloader: choose in Calamares"
        )
        self.expert_algol_card.detail_label.setText(f"Profile: {package_profile.title()}\nPackages: {package_count}\nRepository: BlackArch")
        ready = package_profile != "none" and package_count > 0
        if ready:
            self.expert_ready_label.setText("✓ READY TO DEPLOY  •  Host system + Algol container configured")
        else:
            self.expert_ready_label.setText("✓ READY TO DEPLOY  •  Expert kernel and host configuration only")

    def get_selected_packages(self):
        _profile, _kernel, groups = self.active_profile()
        selected = []
        selected_names = set()
        for storage in groups.values():
            meta = self.category_meta_by_storage.get(id(storage))
            if meta:
                entries = zip(meta["tools"], meta["selected"])
            else:
                entries = ((checkbox.text(), checkbox.isChecked()) for checkbox in storage)
            for package, is_selected in entries:
                if is_selected and package not in selected_names:
                    selected.append(package)
                    selected_names.add(package)
        return selected

    def write_selection_file(self, path):
        profile, kernel, _groups = self.active_profile()
        packages = self.get_selected_packages()
        if not profile:
            return False
        firewall = self.expert_firewall.currentData() if profile == "expert" else "none"
        with open(path, "w", encoding="utf-8") as selection:
            selection.write(f"PROFILE:{profile}\n")
            selection.write(f"KERNELS:{kernel}\n" if "," in kernel else f"KERNEL:{kernel}\n")
            display_manager = "none" if self.selected_desktops() == ["none"] else "lightdm"
            selection.write(f"DISPLAY_MANAGER:{display_manager}\n")
            selection.write(f"DESKTOPS:{','.join(self.selected_desktops())}\n")
            selection.write(f"FIREWALL:{firewall}\n")
            expert_package_profile = self.expert_package_profile.currentData() if profile == "expert" else "none"
            selection.write(f"EXPERT_PACKAGE_PROFILE:{expert_package_profile}\n")
            selection.write(f"PACKAGES:{','.join(packages)}\n")
            gpu_install = self.gpu_scan_completed and self.gpu_install_checkbox.isChecked() and bool(self.gpu_plan)
            gpu_plan = ",".join(self.gpu_plan) if self.gpu_scan_completed else ""
            gpu_devices = ",".join(f"{device['address']}={device['vendor']}:{device['device']}" for device in self.gpu_devices) if self.gpu_scan_completed else ""
            selection.write(f"GPU_INSTALL:{'yes' if gpu_install else 'no'}\n")
            selection.write(f"GPU_PLAN:{gpu_plan}\n")
            selection.write(f"GPU_DEVICES:{gpu_devices}\n")
            community_targets = getattr(self, "community_install_targets", {})
            community_host = sorted(package for package, target in community_targets.items() if target == "host")
            community_algol = sorted(package for package, target in community_targets.items() if target == "algol" and profile != "daily")
            selection.write(f"COMMUNITY_HOST:{','.join(community_host)}\n")
            selection.write(f"COMMUNITY_ALGOL:{','.join(community_algol)}\n")
        return True

    def validate_packages(self, packages):
        pacman_path = "/usr/bin/pacman"
        if not packages or not os.path.exists(pacman_path):
            return True
        try:
            result = subprocess.run([pacman_path, "-Si", *packages], capture_output=True, text=True, timeout=20, check=False, env={**os.environ, "LC_ALL": "C"})
        except (OSError, subprocess.TimeoutExpired):
            return True
        found = set(re.findall(r"^Name\s*:\s*(\S+)", result.stdout, re.MULTILINE))
        missing = [package for package in packages if package not in found]
        if not missing:
            return True
        message = "These packages were not found in the currently enabled repositories:\n\n"
        message += ", ".join(missing[:16])
        if len(missing) > 16:
            message += f"\n... and {len(missing) - 16} more"
        message += "\n\nContinue anyway? BlackArch packages may resolve inside Algol after its repository is configured. AUR packages are not built automatically."
        answer = QMessageBox.question(self, "Package availability warning", message,
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.Yes)
        return answer == QMessageBox.StandardButton.Yes

    def show_install_summary(self, packages, kernel):
        profile, _kernel, _groups = self.active_profile()
        selected_desktops = self.selected_desktops()
        desktop_names = "TTY only" if selected_desktops == ["none"] else " + ".join(desktop.upper() for desktop in selected_desktops) or "Not selected"
        display_manager_label = "Not installed (TTY)" if selected_desktops == ["none"] else "LightDM"
        preview = ", ".join(packages[:24])
        if len(packages) > 24:
            preview += f", ... ({len(packages) - 24} more)"
        summary = (
            f"Profile: {profile}\n"
            f"Desktop sessions: {desktop_names}\n"
            f"Display manager: {display_manager_label}\n"
            f"Kernel: {kernel}\n"
            f"GPU driver installation: {'Enabled' if self.gpu_install_checkbox.isChecked() else 'Disabled'}\n"
            f"Packages: {len(packages)}\n\n"
            f"{preview or 'No packages selected'}"
        )
        summary += "\n\nFilesystem: choose in Calamares"
        answer = QMessageBox.question(self, "Review deployment", summary,
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.Yes)
        return answer == QMessageBox.StandardButton.Yes

    def save_profile(self):
        if not self.require_desktop_selection():
            return
        profile, _kernel, _groups = self.active_profile()
        if not profile:
            QMessageBox.warning(self, "Deployment mode required", "Select a profile before saving it.")
            return
        profile_dir = os.path.expanduser("~/alcor-profiles")
        os.makedirs(profile_dir, exist_ok=True)
        profile_path = os.path.join(profile_dir, f"{profile}.conf")
        try:
            self.write_selection_file(profile_path)
        except OSError as error:
            QMessageBox.critical(self, "Profile could not be saved", str(error))
            return
        QMessageBox.information(self, "Profile saved", f"Profile saved to:\n{profile_path}")

    def export_profile(self):
        if not self.require_desktop_selection():
            return
        profile, _kernel, _groups = self.active_profile()
        if not profile:
            QMessageBox.warning(self, "Deployment mode required", "Select a profile before exporting it.")
            return
        default_dir = os.path.expanduser("~/alcor-profiles")
        os.makedirs(default_dir, exist_ok=True)
        default_path = os.path.join(default_dir, f"{profile}-export.conf")
        path, _selected_filter = QFileDialog.getSaveFileName(self, "Export Alcor profile", default_path, "Alcor profile (*.conf);;All files (*)")
        if not path:
            return
        if not path.lower().endswith(".conf"):
            path += ".conf"
        try:
            self.write_selection_file(path)
        except OSError as error:
            QMessageBox.critical(self, "Profile export failed", str(error))
            return
        QMessageBox.information(self, "Profile exported", f"Profile file created:\n{path}")

    @staticmethod
    def _read_profile_file(path):
        if os.path.getsize(path) > 2 * 1024 * 1024:
            raise ValueError("Profile file is too large.")
        values = {}
        with open(path, "r", encoding="utf-8") as profile_file:
            for line_number, raw_line in enumerate(profile_file, 1):
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                key, separator, value = line.partition(":")
                if not separator:
                    continue
                key = key.strip().upper()
                if re.fullmatch(r"[A-Z_]+", key):
                    values[key] = value.strip()
        return values

    def _infer_expert_package_profile(self, packages):
        if not packages:
            return "none"
        scores = {}
        for profile_name, source_groups in self.expert_package_sources.items():
            known = set()
            for storage in source_groups.values():
                meta = self.category_meta_by_storage.get(id(storage))
                if meta:
                    known.update(meta["tools"])
                else:
                    known.update(checkbox.text() for checkbox in storage)
            scores[profile_name] = len(packages.intersection(known))
        best = max(scores, key=scores.get) if scores else "none"
        return best if scores.get(best, 0) else "none"

    def _apply_imported_packages(self, packages):
        _profile, _kernel, groups = self.active_profile()
        known = set()
        for storage in groups.values():
            meta = self.category_meta_by_storage.get(id(storage))
            if meta:
                tools = meta["tools"]
                selected = [name in packages for name in tools]
                meta["selected"] = selected
                known.update(tools)
                if meta["built"]:
                    for checkbox, checked in zip(meta["storage"], selected):
                        checkbox.blockSignals(True)
                        checkbox.setChecked(checked)
                        checkbox.blockSignals(False)
            else:
                for checkbox in storage:
                    is_selected = checkbox.text() in packages
                    checkbox.blockSignals(True)
                    checkbox.setChecked(is_selected)
                    checkbox.blockSignals(False)
                    known.add(checkbox.text())
        self.update_package_count()
        return known

    def import_profile(self):
        start_dir = os.path.expanduser("~/alcor-profiles")
        path, _selected_filter = QFileDialog.getOpenFileName(self, "Import Alcor profile", start_dir if os.path.isdir(start_dir) else os.path.expanduser("~"), "Alcor profile (*.conf *.txt);;All files (*)")
        if not path:
            return
        try:
            values = self._read_profile_file(path)
        except (OSError, UnicodeError, ValueError) as error:
            QMessageBox.critical(self, "Profile could not be read", str(error))
            return
        profile = values.get("PROFILE", "").strip().lower()
        valid_profiles = {"pentest", "daily", "carma", "expert"}
        if profile not in valid_profiles:
            QMessageBox.warning(self, "Invalid profile", "The selected file does not contain a supported Alcor profile.")
            return
        raw_packages = values.get("PACKAGES", "")
        packages = {name.strip() for name in raw_packages.split(",") if name.strip() and re.fullmatch(r"[A-Za-z0-9@._:+-]+", name.strip())}
        if raw_packages and not packages:
            QMessageBox.warning(self, "Invalid package list", "The profile contains no valid package names.")
            return
        desktop_values = {item.strip().lower() for item in values.get("DESKTOPS", "").split(",") if item.strip().lower() in {"xfce", "hyprland", "none"}}
        if "none" in desktop_values:
            desktop_values = {"none"}
        kernel = values.get("KERNEL", values.get("KERNELS", "")).split(",")[0].strip()
        radio_by_profile = {"pentest": self.radio_pentest, "daily": self.radio_daily, "carma": self.radio_carma, "expert": self.radio_expert}
        radio_by_profile[profile].setChecked(True)
        if profile == "carma":
            index = self.carma_kernel.findData(kernel)
            self.carma_kernel.setCurrentIndex(index if index >= 0 else 0)
        elif profile == "expert":
            index = self.expert_kernel.findData(kernel)
            if index >= 0:
                self.expert_kernel.setCurrentIndex(index)
            requested_expert_profile = values.get("EXPERT_PACKAGE_PROFILE", "").lower()
            if requested_expert_profile not in {"none", "pentest", "daily", "carma"} or (requested_expert_profile == "none" and packages):
                requested_expert_profile = self._infer_expert_package_profile(packages)
            profile_index = self.expert_package_profile.findData(requested_expert_profile)
            self.expert_package_profile.setCurrentIndex(profile_index if profile_index >= 0 else 0)
        elif profile == "daily":
            if kernel and kernel != "linux-cachyos":
                QMessageBox.warning(self, "Kernel mismatch", "Daily uses the fixed CachyOS BORE kernel. The saved kernel value was ignored.")
        elif profile == "pentest":
            if kernel and kernel != "linux":
                QMessageBox.warning(self, "Kernel mismatch", "Pentest uses the standard Linux kernel. The saved kernel value was ignored.")

        self.desktop_none.setChecked(False)
        self.desktop_xfce.setChecked("xfce" in desktop_values)
        self.desktop_hyprland.setChecked("hyprland" in desktop_values)
        self.desktop_none.setChecked("none" in desktop_values)
        self.update_desktop_selection_status()
        firewall = values.get("FIREWALL", "none").lower()
        firewall_index = self.expert_firewall.findData(firewall if firewall in {"none", "ufw"} else "none")
        self.expert_firewall.setCurrentIndex(max(0, firewall_index))
        known_packages = self._apply_imported_packages(packages)
        ignored = sorted(packages - known_packages)

        community_targets = {}
        supported_community = {"lightpacket", "lightbpf", "cza"}
        for package in values.get("COMMUNITY_HOST", "").split(","):
            package = package.strip().lower()
            if package in supported_community:
                community_targets[package] = "host"
        if profile != "daily":
            for package in values.get("COMMUNITY_ALGOL", "").split(","):
                package = package.strip().lower()
                if package in supported_community:
                    community_targets[package] = "algol"
        self.community_install_targets = community_targets
        self.update_community_target_availability()

        self.gpu_scan_completed = False
        self.gpu_devices = []
        self.gpu_plan = []
        self.gpu_install_checkbox.blockSignals(True)
        self.gpu_install_checkbox.setChecked(False)
        self.gpu_install_checkbox.setVisible(False)
        self.gpu_install_checkbox.setEnabled(False)
        self.gpu_install_checkbox.blockSignals(False)
        self.gpu_status_label.setText("Profile imported. Scan this computer's graphics hardware separately.")
        self.tool_search.clear()
        self.switch_panel()
        self.update_package_count()
        message = f"Imported {profile.title()} profile from:\n{path}\n\n{len(packages) - len(ignored)} package selections restored."
        if ignored:
            message += "\n\nPackages not present in this profile version were skipped: " + ", ".join(ignored[:12])
            if len(ignored) > 12:
                message += f" and {len(ignored) - 12} more"
        message += "\n\nGPU driver choices were reset because hardware belongs to this computer."
        QMessageBox.information(self, "Profile imported", message)

    def save_and_launch(self):
        if not self.require_desktop_selection():
            return
        profile, kernel, _groups = self.active_profile()
        if not profile:
            QMessageBox.warning(self, "Deployment mode required", "Select a deployment mode before continuing.")
            return
        packages = self.get_selected_packages()
        if not packages and not (profile == "expert" and self.expert_package_profile.currentData() == "none"):
            QMessageBox.warning(self, "No packages selected", "Select at least one package before continuing.")
            return
        if not self.validate_packages(packages) or not self.show_install_summary(packages, kernel):
            return
        self.write_selection_file(self.selection_file)
        self.btn_launch.setEnabled(False)
        self.launch_progress = QProgressDialog("Starting Calamares...", None, 0, 0, self)
        self.launch_progress.setWindowTitle("Alcor Deployment")
        self.launch_progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.launch_progress.setCancelButton(None)
        self.launch_progress.show()
        QApplication.processEvents()
        try:
            calamares_command = " ".join(["sudo", "env", shlex.quote(f"ALCOR_SELECTION_FILE={self.selection_file}"), "calamares"])
            subprocess.Popen(["xfce4-terminal", "--hold", "--command", calamares_command])
            QTimer.singleShot(900, self.launch_progress.close)
            QTimer.singleShot(1000, self.close)
        except OSError as error:
            self.launch_progress.close()
            self.btn_launch.setEnabled(True)
            QMessageBox.critical(self, "Calamares could not start", str(error))

    def init_community_ui(self):
        scroll = QScrollArea()
        scroll.setObjectName("communityScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(11)

        title = QLabel("ALCOR COMMUNITY")
        title.setObjectName("communityPageTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        description = QLabel("Community-maintained tools and projects for the Alcor ecosystem.")
        description.setObjectName("communityPageIntro")
        description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        description.setWordWrap(True)
        layout.addWidget(description)

        security_notice = QFrame()
        security_notice.setObjectName("communitySecurityNotice")
        notice_layout = QVBoxLayout(security_notice)
        notice_layout.setContentsMargins(14, 12, 14, 12)
        notice_layout.setSpacing(6)
        security_title = QToolButton()
        security_title.setObjectName("communitySecurityTitle")
        security_title.setText("Third-party installation and security notes")
        security_title.setCheckable(True)
        security_title.setChecked(False)
        security_title.setArrowType(Qt.ArrowType.RightArrow)
        security_title.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        notice_layout.addWidget(security_title)
        security_body = QLabel(
            "Community projects are maintained independently and may change after an Alcor release. "
            "Review the source code, installation scripts, package commands and upstream change history "
            "before downloading or running anything. Selecting CZA downloads and runs its upstream "
            "installer with system-wide permissions in the Host or Algol target available for the "
            "selected profile. If you are unsure, do not install it on the Host — skip it. Algol is "
            "rootful and host-integrated, not a security boundary. Alcor does not audit, maintain or "
            "guarantee third-party projects; use them at your own risk."
        )
        security_body.setObjectName("communitySecurityBody")
        security_body.setWordWrap(True)
        security_body.setVisible(False)
        security_title.toggled.connect(lambda expanded: (security_body.setVisible(expanded), security_title.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)))
        notice_layout.addWidget(security_body)
        layout.addWidget(security_notice)

        community_dir = os.path.join(self.logo_dir, "comminty")
        if not os.path.isdir(community_dir):
            community_dir = os.path.join(self.logo_dir, "community")

        community_tools = [
            {
                "name": "LightPacket",
                "package": "lightpacket",
                "logo": "LightPacket-Logo.png",
                "github": "https://github.com/Light-Projects/LightPacket",
                "description": "Python Packet Manipulation Library",
                "readme": """
                <h3>Overview</h3>
                <p>LightPacket is a Python library designed for building, dissecting, capturing and replaying network packets. It combines a Scapy-style layered packet model with protocol dissection, filtering and capture utilities.</p>
                <h3>Packet Construction and Dissection</h3>
                <p>Packets can be constructed by stacking protocol layers with the <b>/</b> operator and serialized into wire-format bytes using the build interface. Incoming raw frames can be inspected through DetectLayer, with access to packet layers and fields.</p>
                <h3>Protocol Coverage</h3>
                <ul><li>Ethernet II, VLAN and QinQ</li><li>ARP, LLC, STP and Linux cooked capture</li><li>IPv4, IPv6, TCP and UDP</li><li>PPP, PPPoE and EAPOL</li><li>IEEE 802.11 wireless frame layers</li></ul>
                <h3>Filtering and LightBPF Integration</h3>
                <p>LightPacket integrates the LightBPF classic Berkeley Packet Filter engine. Filters can be compiled and evaluated in Python, or attached to supported Linux sockets through SO_ATTACH_FILTER.</p>
                <h3>Live Capture and Socket Backends</h3>
                <ul><li><b>Sniffer:</b> Streaming capture with callbacks, packet limits, timeouts and filtering.</li><li><b>L2Socket:</b> libpcap/Npcap-backed Layer 2 socket.</li><li><b>L2Packet:</b> Linux AF_PACKET implementation.</li></ul>
                <p>Backend selection depends on the operating system and available system facilities.</p>
                <h3>PCAP, PCAPNG and Replay</h3>
                <p>Pure-Python modules support reading and writing PCAP and PCAPNG capture files without requiring a native capture library for file operations. The replay utilities support configurable timing, loops and jitter.</p>
                <h3>Installation Requirements</h3>
                <p>Python 3.8 or later. Live capture has additional platform-specific requirements. Linux raw packet operations may require elevated privileges or appropriate capabilities. Windows requires Npcap for the libpcap-compatible backend.</p>
                <p><b>Version noted in the existing Alcor summary:</b> 1.0.4<br><b>Latest PyPI release observed:</b> 1.0.3 (2026-11-06; verify the version-source difference)<br><b>Latest GitHub commit:</b> 2026-11-14 23:50 (+03:00), <b>55cedad8</b><br><b>Files changed in that commit:</b> BaseLayer.py, Dot3.py, EthernetII.py, LLC.py, Layers/register.py, Wireless/wlan.py, ipv4.py, ipv6.py, platforms/linux/sll.py, ppp.py, tcp.py, tests/test_register.py, udp.py<br><b>GitHub commit signature:</b> unsigned<br><b>Alcor tracking baseline:</b> 2026-11-20<br><b>License:</b> Mozilla Public License 2.0</p>
                """,
                "install": "pip install lightpacket"
            },
            {
                "name": "LightBPF",
                "package": "lightbpf",
                "logo": "LightBPF.svg",
                "github": "https://github.com/Light-Projects/LightBPF",
                "description": "Pure-Python Berkeley Packet Filter Engine",
                "readme": """
                <h3>Overview</h3>
                <p>LightBPF is a standalone, pure-Python Berkeley Packet Filter engine for packet inspection, filtering and network security applications. It implements the classic BPF pipeline without requiring native C dependencies.</p>
                <h3>Compiler Architecture</h3>
                <p>The engine processes filter expressions through a complete compilation pipeline:</p>
                <ul><li><b>Lexer:</b> Tokenizes filter expressions.</li><li><b>Parser:</b> Builds an Abstract Syntax Tree.</li><li><b>Compiler:</b> Generates classic BPF instructions.</li><li><b>Disassembler:</b> Converts bytecode into readable instructions.</li><li><b>Emulator:</b> Executes compiled filters in Python.</li></ul>
                <h3>Protocol and Filter Support</h3>
                <ul><li>IPv4 and IPv6 dual-stack filtering</li><li>TCP, UDP, ICMP, ARP and Ethernet</li><li>VLAN and MPLS expressions</li><li>Host, network, source and destination filters</li><li>Port and port-range filtering</li><li>Raw packet byte access and arithmetic expressions</li><li>TCP flags and ICMP type fields</li></ul>
                <h3>Offline Packet Filtering</h3>
                <p>BpfEmulator can execute compiled filters directly against raw packet bytes in Python. This makes it possible to test filtering logic without opening raw sockets or requiring root privileges.</p>
                <h3>Linux Kernel Integration</h3>
                <p>Compiled filters can be packaged into Linux sock_fprog structures and attached to supported raw sockets using SO_ATTACH_FILTER. Actual raw socket operations still require appropriate system permissions.</p>
                <h3>Compiler Optimizations</h3>
                <ul><li>Short-circuit boolean control flow</li><li>Relative jump resolution and jump threading</li><li>Register spilling through scratch memory</li><li>Dynamic IPv4 header-length tracking</li><li>VLAN offset handling</li><li>BPF_JSET bitmask optimization</li><li>AST algebraic optimization</li><li>Compiler state isolation</li></ul>
                <h3>Additional Platform Support</h3>
                <p>The supplied 1.2.1 release notes describe BSD kernel structure support, PPP and PPPoE protocol handling, and additional compiler optimizations.</p>
                <h3>Dependencies and License</h3>
                <p>The core filtering engine is implemented in pure Python and does not require libpcap, GCC or an external native BPF compiler for offline operations.</p>
                <p><b>Version stated in the supplied release-note summary:</b> 1.2.1<br><b>Latest PyPI release observed:</b> 1.0.0 (2026-09-24; verify the version-source difference)<br><b>Latest GitHub commit:</b> 2026-11-13 00:12 (+03:00), <b>326fb0bc</b><br><b>Files changed in that commit:</b> SECURITY.md<br><b>GitHub commit signature:</b> unsigned<br><b>Alcor tracking baseline:</b> 2026-11-20<br><b>License:</b> Mozilla Public License 2.0</p>
                """,
                "install": "pip install lightbpf"
            },
            {
                "name": "CZA",
                "package": "cza",
                "install_kind": "shell_script",
                "logo": "",
                "logo_text": "CZA",
                "github": "https://gitlab.com/ranonimolan/cza",
                "description": "Modern terminal application catalogue and installer",
                "readme": """
                <h3>Overview</h3>
                <p>CZA is an independently maintained command-line application catalogue and installer. It provides package search, package information, install/removal commands, catalogue updates and English/Turkish language selection.</p>
                <h3>Alcor Integration</h3>
                <p>Selecting CZA adds the CZA command-line client to the chosen installation target. Choose <b>Host</b> or <b>Algol</b> when prompted. Alcor invokes the upstream installer with <b>--global</b> inside that selected target; it does not automatically install any applications from CZA's catalogue.</p>
                <h3>Security Review Notes</h3>
                <ul><li>The upstream installer is fetched from the mutable <b>main</b> branch. The reviewed installer did not show checksum or signature verification for the downloaded binary.</li><li>CZA retrieves its package catalogues from the upstream repository. Catalogue entries can change independently of the Alcor ISO.</li><li>The reviewed CZA source passes a catalogue-provided install command to <b>/bin/bash -c</b> after asking for confirmation. Treat catalogue commands as executable code, not harmless metadata.</li><li>The <b>--global</b> mode installs system-wide in the selected target. Host means the installed Host system. Algol is a rootful, host-integrated container and is not a security boundary.</li></ul>
                <h3>Tracked Upstream Revision</h3>
                <p><b>Alcor Community entry added:</b> 2026-11-20<br><b>Latest upstream commit observed:</b> 2026-11-14 21:46 (+03:00), <b>ec90216f</b> — binary size update.<br><b>install.sh last changed:</b> 2026-10-17 14:25 (+03:00), <b>1d56e731</b>.<br><b>src/ops.rs last changed:</b> 2026-11-14 19:31 (+03:00), <b>a8776acb</b>.<br><b>packages-en.json last changed:</b> 2026-11-14.<br><b>dist/cza-linux-x86_64 last changed:</b> 2026-11-14 21:46 (+03:00), <b>ec90216f</b>.<br><b>Version in Cargo.toml:</b> 0.1.2<br><b>License:</b> BSD-3-Clause</p>
                <p>These are upstream timestamps observed on 2026-11-20, not a security audit or a guarantee that remote files remain unchanged. See COMMUNITY_CHANGELOG.md for Alcor's recorded review baseline.</p>
                """,
            }
        ]

        self.community_install_targets = {}
        self.community_tool_widgets = {}
        tools_card = QFrame()
        tools_card.setObjectName("communityProjectsPanel")
        tools_layout = QVBoxLayout(tools_card)
        tools_layout.setContentsMargins(10, 10, 10, 10)
        tools_layout.setSpacing(10)
        category_title = QLabel("PROJECTS")
        category_title.setObjectName("communityProjectsTitle")
        tools_layout.addWidget(category_title)

        for tool in community_tools:
            card = QFrame()
            card.setObjectName("communityToolCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 11, 12, 11)
            card_layout.setSpacing(7)
            header = QHBoxLayout()
            header.setSpacing(12)
            logo_label = QLabel()
            logo_label.setObjectName("communityLogo")
            logo_label.setFixedSize(72, 72)
            logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            logo_path = os.path.join(community_dir, tool["logo"])
            logo_icon = QIcon(logo_path)
            if not logo_icon.isNull():
                logo_label.setPixmap(logo_icon.pixmap(QSize(64, 64)))
            else:
                logo_label.setText(tool.get("logo_text", "LOGO"))
                logo_label.setObjectName("communityLogoFallback")
            header.addWidget(logo_label)
            external_only = bool(tool.get("external_only"))
            checkbox = None
            if external_only:
                project_name = QLabel(tool["name"])
                project_name.setObjectName("communityExternalProjectTitle")
                project_name.setMinimumHeight(55)
                project_name.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                manual_badge = QLabel("MANUAL REVIEW ONLY")
                manual_badge.setObjectName("communityManualReviewBadge")
                header.addWidget(project_name, 1)
                header.addWidget(manual_badge)
            else:
                checkbox = QCheckBox(tool["name"])
                checkbox.setObjectName("communityToolCheck")
                checkbox.setMinimumHeight(46)
                header.addWidget(checkbox, 1)
            card_layout.addLayout(header)
            short_description = QLabel(tool["description"])
            short_description.setObjectName("communityToolDescription")
            short_description.setWordWrap(True)
            card_layout.addWidget(short_description)
            details_button = QPushButton("Show details")
            details_button.setCheckable(True)
            details_button.setChecked(False)
            card_layout.addWidget(details_button)
            details = QLabel()
            details.setObjectName("communityReadme")
            details.setTextFormat(Qt.TextFormat.RichText)
            details.setWordWrap(True)
            details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            details.hide()
            card_layout.addWidget(details)
            repo_button = QPushButton("Open Project Repository  ↗")
            repo_button.setObjectName("communityRepoButton")
            repo_button.setCursor(Qt.CursorShape.PointingHandCursor)
            repo_button.clicked.connect(lambda _checked=False, url=tool["github"]: QDesktopServices.openUrl(QUrl(url)))
            repo_button.hide()
            card_layout.addWidget(repo_button)

            def toggle_details(expanded, info=details, repository=repo_button, button=details_button, readme=tool["readme"]):
                if expanded and not info.property("contentLoaded"):
                    info.setText(readme)
                    info.setProperty("contentLoaded", True)
                info.setVisible(expanded)
                repository.setVisible(expanded)
                button.setText("Hide details" if expanded else "Show details")
            details_button.toggled.connect(toggle_details)
            target_label = QLabel()
            target_label.setObjectName("communityInstallTarget")
            target_label.hide()
            card_layout.addWidget(target_label)

            if not external_only:
                self.community_tool_widgets[tool["package"]] = {
                    "checkbox": checkbox,
                    "details_toggle": details_button,
                    "target_label": target_label,
                }

                def handle_selection(checked, item=tool, checkbox_widget=checkbox, target_status=target_label, details_toggle=details_button):
                    if not checked:
                        self.community_install_targets.pop(item["package"], None)
                        details_toggle.setChecked(False)
                        target_status.hide()
                        return

                    profile, _kernel, _groups = self.active_profile()
                    algol_available = profile in {"pentest", "carma", "expert"}
                    details_toggle.setChecked(True)

                    if item.get("install_kind") == "shell_script":
                        if algol_available:
                            warning_text = (
                                "CZA is installed by downloading and executing its upstream install.sh script with --global. "
                                "The script comes from the mutable GitLab main branch and installs system-wide in the target "
                                "you choose (Host or Algol). Review the current script first. Algol is rootful and "
                                "host-integrated, not a security boundary. Continue to choose a target?"
                            )
                        else:
                            warning_text = (
                                "CZA is installed by downloading and executing its upstream install.sh script with --global. "
                                "The script comes from the mutable GitLab main branch and installs system-wide on the Host. "
                                "The Daily profile does not include Algol. Review the current script first. Continue?"
                            )
                        approval = QMessageBox.warning(
                            self, "Third-party installer execution", warning_text,
                            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                            QMessageBox.StandardButton.No,
                        )
                        if approval != QMessageBox.StandardButton.Yes:
                            checkbox_widget.blockSignals(True)
                            checkbox_widget.setChecked(False)
                            checkbox_widget.blockSignals(False)
                            details_toggle.setChecked(False)
                            target_status.hide()
                            return

                    dialog = QMessageBox(self)
                    dialog.setWindowTitle("Installation Target")
                    dialog.setText(f'Where should {item["name"]} be installed?')
                    if item.get("install_kind") == "shell_script":
                        if algol_available:
                            dialog.setInformativeText("CZA will run its upstream installer with --global inside the selected target. Host = installed Host; Algol = rootful Distrobox environment.")
                        else:
                            dialog.setInformativeText("The Daily profile does not include Algol. CZA will be installed on the Host.")
                    else:
                        if algol_available:
                            dialog.setInformativeText("Choose the Python installation environment.")
                        else:
                            dialog.setInformativeText("The Daily profile does not include Algol. Choose Host to install this project.")

                    algol_button = None
                    if algol_available:
                        algol_button = dialog.addButton("Algol", QMessageBox.ButtonRole.AcceptRole)
                    host_button = dialog.addButton("Host", QMessageBox.ButtonRole.AcceptRole)
                    dialog.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
                    dialog.exec()
                    selected = dialog.clickedButton()
                    if algol_available and selected == algol_button:
                        target = "algol"
                    elif selected == host_button:
                        target = "host"
                    else:
                        checkbox_widget.blockSignals(True)
                        checkbox_widget.setChecked(False)
                        checkbox_widget.blockSignals(False)
                        details_toggle.setChecked(False)
                        target_status.hide()
                        return
                    self.community_install_targets[item["package"]] = target
                    target_status.setText(f'INSTALL TARGET: {target.upper()}')
                    target_status.show()
                checkbox.toggled.connect(handle_selection)

            tools_layout.addWidget(card)

        layout.addWidget(tools_card)
        footer = QFrame()
        footer.setObjectName("communityContributionCard")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(16, 14, 16, 14)
        footer_layout.setSpacing(14)
        footer_text_layout = QVBoxLayout()
        footer_text_layout.setSpacing(5)
        footer_title = QLabel("Want to add your tool to Alcor Community?")
        footer_title.setObjectName("communityContributionText")
        footer_title.setStyleSheet("font-size: 14px;")
        footer_description = QLabel("Join our community and share your project with us.")
        footer_description.setObjectName("communityContributionHint")
        footer_description.setWordWrap(True)
        footer_text_layout.addWidget(footer_title)
        footer_text_layout.addWidget(footer_description)
        discord_button = QPushButton("Discord Community")
        discord_button.setObjectName("communityDiscordButton")
        discord_button.setCursor(Qt.CursorShape.PointingHandCursor)
        community_website_url = "https://alcorlinux.netlify.app/"

        def open_community_website():
            if not community_website_url:
                QMessageBox.information(self, "Website URL", "Set your website URL in init_community_ui().")
                return
            QDesktopServices.openUrl(QUrl(community_website_url))
        discord_button.clicked.connect(open_community_website)
        footer_layout.addLayout(footer_text_layout, 1)
        footer_layout.addWidget(discord_button)
        layout.addWidget(footer)
        layout.addStretch(1)
        scroll.setWidget(page)
        return scroll


if __name__ == '__main__':
    app = QApplication(sys.argv)
    win = AlcorFrontend()
    win.showMaximized()
    sys.exit(app.exec())
