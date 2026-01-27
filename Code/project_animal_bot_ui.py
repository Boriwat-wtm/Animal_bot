"""Unified PyQt6 UI for Duck Farm and Fishing automation (Pastel Green Theme)."""

from __future__ import annotations

import time
from typing import Optional

from PyQt6 import QtCore, QtWidgets, QtGui
import keyboard
import pyautogui

from duck_farm_bot_v2 import (
    CAR1_CAPACITY,
    CAR2_CAPACITY,
    CAR3_CAPACITY,
    DuckFarmBot,
    IMAGE_PATH,
)
from fishing_bot_v2 import FishingBot, RESOLUTION_PROFILES
from new_server_bot import NewServerBot


class StatusCard(QtWidgets.QFrame):
    """A beautiful card to display status metrics."""
    def __init__(self, title: str, icon: str, parent: Optional[QtWidgets.QWidget] = None):
        super().__init__(parent)
        self.setObjectName("StatusCard")
        
        # Main Layout
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(5)

        # Title Row (Icon + Text)
        title_label = QtWidgets.QLabel(f"{icon}  {title}")
        title_label.setObjectName("StatusCardTitle")
        title_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(title_label)

        # Value Row
        self.value_label = QtWidgets.QLabel("--")
        self.value_label.setObjectName("StatusCardValue")
        self.value_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.value_label)

    def set_value(self, text: str, color: str = "#2d3436") -> None:
        self.value_label.setText(text)
        # Dynamic color update for the value text
        self.value_label.setStyleSheet(f"color: {color}; font-size: 20px; font-weight: 700; border: none; background: transparent;")


class DuckBotWorker(QtCore.QThread):
    log = QtCore.pyqtSignal(str)
    update = QtCore.pyqtSignal(str, object)
    finished = QtCore.pyqtSignal()

    def __init__(self, params: dict[str, int], parent: Optional[QtCore.QObject] = None):
        super().__init__(parent)
        self.params = params
        self.bot = DuckFarmBot(gui_callback=self._handle_bot_update)

    def _handle_bot_update(self, update_type: str, value) -> None:
        if update_type == "log":
            self.log.emit(str(value))
        else:
            self.update.emit(update_type, value)

    def run(self) -> None:
        self.bot.start(
            initial_delay_minutes=self.params["delay"],
            car1_start=self.params["car1_current"],
            car2_start=self.params["car2_current"],
            car3_start=self.params["car3_current"],
            car1_max_limit=self.params["car1_max"],
            car2_max_limit=self.params["car2_max"],
            car3_max_limit=self.params["car3_max"],
            run_in_thread=False,
        )
        self.finished.emit()

    def request_stop(self) -> None:
        self.bot.stop()

    def request_finish_round(self) -> None:
        self.bot.finish_round_and_stop()


class FishingWorker(QtCore.QThread):
    log = QtCore.pyqtSignal(str)
    status = QtCore.pyqtSignal(str)
    time_to_eat = QtCore.pyqtSignal(str)
    time_to_reset = QtCore.pyqtSignal(str)
    finished = QtCore.pyqtSignal()
    alert = QtCore.pyqtSignal(str, str)

    def __init__(
        self,
        resolution_key: str,
        current_hunger: int,
        eat_threshold: int,
        check_fishing: bool,
        parent: Optional[QtCore.QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.resolution_key = resolution_key
        self.current_hunger = current_hunger
        self.eat_threshold = eat_threshold
        self.check_fishing = check_fishing
        self.bot = FishingBot(callback=self._handle_event)

    def _handle_event(self, kind: str, payload: object) -> None:
        if kind == "log":
            self.log.emit(str(payload))
        elif kind == "status":
            self.status.emit(str(payload))
        elif kind == "time_to_eat":
            self.time_to_eat.emit(str(payload))
        elif kind == "time_to_reset":
            self.time_to_reset.emit(str(payload))
        elif kind == "alert":
            if isinstance(payload, tuple) and len(payload) == 2:
                title, msg = payload
                self.alert.emit(str(title), str(msg))

    def run(self) -> None:
        try:
            self.bot.update_config(
                resolution=self.resolution_key,
                current_hunger=self.current_hunger,
                check_fishing=self.check_fishing,
                threshold=self.eat_threshold,
                image_path_root=IMAGE_PATH,
            )
            self.bot.start()
        finally:
            self.finished.emit()

    def request_stop(self) -> None:
        self.bot.stop()


class NewServerWorker(QtCore.QThread):
    log = QtCore.pyqtSignal(str)
    status = QtCore.pyqtSignal(str)
    next_eat = QtCore.pyqtSignal(str)
    next_trash = QtCore.pyqtSignal(str)
    finished = QtCore.pyqtSignal()

    def __init__(
        self,
        current_hunger: int,
        eat_threshold: int,
        enable_trash: bool,
        strawberry_source: str = "Find by Image",
        fixed_coords: Optional[tuple[int, int]] = None,
        parent: Optional[QtCore.QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.current_hunger = current_hunger
        self.eat_threshold = eat_threshold
        self.enable_trash = enable_trash
        self.strawberry_source: str = strawberry_source
        self.fixed_coords: Optional[tuple[int, int]] = fixed_coords
        self.bot = NewServerBot(callback=self._handle_event)
        # Configure bot with initial values; fixed pos may be set later
        self.bot.update_config(self.current_hunger, self.eat_threshold, "", self.enable_trash)
        

    def _handle_event(self, kind: str, payload: object) -> None:
        if kind == "log":
            self.log.emit(str(payload))
        elif kind == "status":
            self.status.emit(str(payload))
        elif kind == "next_eat":
            self.next_eat.emit(str(payload))
        elif kind == "next_trash":
            self.next_trash.emit(str(payload))

    def run(self) -> None:
        try:
            # Determine fixed coords (if the worker was configured to use fixed position)
            if hasattr(self, 'strawberry_source') and self.strawberry_source.startswith('Fixed'):
                fixed = getattr(self, 'fixed_coords', None) or (800, 292)
            else:
                fixed = None

            # Configure bot (pass IMAGE_PATH and optional fixed strawberry pos)
            self.bot.update_config(
                current_hunger=self.current_hunger,
                eat_threshold=self.eat_threshold,
                image_path_root=IMAGE_PATH,
                enable_trash=self.enable_trash,
                strawberry_fixed_pos=fixed,
            )
            self.bot.start()
        finally:
            self.finished.emit()

    def request_stop(self) -> None:
        self.bot.stop()


class ProjectAnimalBotUI(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Project Animal Manager")
        self.setFixedSize(520, 720)

        self.duck_worker: Optional[DuckBotWorker] = None
        self.fishing_worker: Optional[FishingWorker] = None
        self.new_server_worker: Optional[NewServerWorker] = None
        self.active_mode: Optional[str] = None

        self._build_ui()
        self._apply_palette()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(central)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Minimal header
        header = QtWidgets.QLabel("Project Animal Manager")
        header.setObjectName("AppHeader")
        header.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("MainTabs")
        layout.addWidget(self.tabs, stretch=1)

        self.tabs.addTab(self._build_duck_tab(), "🦆  Duck Farm (VIP)")
        self.tabs.addTab(self._build_fishing_tab(), "🎣  Fishing")
        self.tabs.addTab(self._build_new_server_tab(), "🍓  Strawberry (New Server)")

        controls = QtWidgets.QHBoxLayout()
        controls.setSpacing(12)

        self.start_button = QtWidgets.QPushButton("Start Bot")
        self.start_button.setObjectName("StartButton")
        self.start_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.start_button.clicked.connect(self.start_bot)
        controls.addWidget(self.start_button)

        self.stop_button = QtWidgets.QPushButton("Stop")
        self.stop_button.setObjectName("StopButton")
        self.stop_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_bot)
        controls.addWidget(self.stop_button)

        self.finish_button = QtWidgets.QPushButton("Finish Round")
        self.finish_button.setObjectName("FinishButton")
        self.finish_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.finish_button.setEnabled(False)
        self.finish_button.clicked.connect(self.finish_round)
        controls.addWidget(self.finish_button)

        layout.addLayout(controls)

        self.log_box = QtWidgets.QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setObjectName("LogBox")
        self.log_box.setPlaceholderText("Activity logs will appear here...")
        layout.addWidget(self.log_box, stretch=1)

        self.setCentralWidget(central)

    def _build_duck_tab(self) -> QtWidgets.QWidget:
        tab = QtWidgets.QWidget()
        grid = QtWidgets.QGridLayout(tab)
        grid.setContentsMargins(12, 12, 12, 12)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(14)

        self.duck_delay_input = QtWidgets.QSpinBox()
        self.duck_delay_input.setRange(0, 1440)
        self.duck_delay_input.setSuffix(" min")
        grid.addWidget(QtWidgets.QLabel("First Meal Delay"), 0, 0)
        grid.addWidget(self.duck_delay_input, 1, 0)

        self.car1_current = QtWidgets.QSpinBox()
        self.car1_current.setRange(0, CAR1_CAPACITY)
        self.car1_max = QtWidgets.QSpinBox()
        self.car1_max.setRange(0, 50)
        self.car1_max.setValue(CAR1_CAPACITY)
        grid.addWidget(QtWidgets.QLabel("Car 1 Current"), 0, 1)
        grid.addWidget(self.car1_current, 1, 1)
        grid.addWidget(QtWidgets.QLabel("Car 1 Max"), 0, 2)
        grid.addWidget(self.car1_max, 1, 2)

        self.car2_current = QtWidgets.QSpinBox()
        self.car2_current.setRange(0, CAR2_CAPACITY)
        self.car2_max = QtWidgets.QSpinBox()
        self.car2_max.setRange(0, 50)
        self.car2_max.setValue(CAR2_CAPACITY)
        grid.addWidget(QtWidgets.QLabel("Car 2 Current"), 2, 1)
        grid.addWidget(self.car2_current, 3, 1)
        grid.addWidget(QtWidgets.QLabel("Car 2 Max"), 2, 2)
        grid.addWidget(self.car2_max, 3, 2)

        self.car3_current = QtWidgets.QSpinBox()
        self.car3_current.setRange(0, CAR3_CAPACITY)
        self.car3_max = QtWidgets.QSpinBox()
        self.car3_max.setRange(0, 50)
        self.car3_max.setValue(CAR3_CAPACITY)
        grid.addWidget(QtWidgets.QLabel("Car 3 Current"), 4, 1)
        grid.addWidget(self.car3_current, 5, 1)
        grid.addWidget(QtWidgets.QLabel("Car 3 Max"), 4, 2)
        grid.addWidget(self.car3_max, 5, 2)

        card_layout = QtWidgets.QHBoxLayout()
        card_layout.setSpacing(12)
        self.duck_next_meal_card = StatusCard("Next Meal in", "🥗")
        self.duck_server_card = StatusCard("Server Reset", "🛡️")
        self.duck_action_card = StatusCard("Current Action", "⚙️")
        card_layout.addWidget(self.duck_next_meal_card)
        card_layout.addWidget(self.duck_server_card)
        card_layout.addWidget(self.duck_action_card)
        grid.addLayout(card_layout, 6, 0, 1, 3)

        return tab

    def _build_fishing_tab(self) -> QtWidgets.QWidget:
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(14)

        form = QtWidgets.QGridLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)

        self.resolution_combo = QtWidgets.QComboBox()
        self.resolution_combo.addItems(RESOLUTION_PROFILES.keys())
        form.addWidget(QtWidgets.QLabel("Resolution"), 0, 0)
        form.addWidget(self.resolution_combo, 1, 0)

        self.current_hunger_input = QtWidgets.QSpinBox()
        self.current_hunger_input.setRange(0, 100)
        self.current_hunger_input.setValue(100)
        form.addWidget(QtWidgets.QLabel("Current Hunger (%)"), 0, 1)
        form.addWidget(self.current_hunger_input, 1, 1)

        self.threshold_input = QtWidgets.QSpinBox()
        self.threshold_input.setRange(0, 99)
        self.threshold_input.setValue(10)
        form.addWidget(QtWidgets.QLabel("Eat at Threshold (%)"), 0, 2)
        form.addWidget(self.threshold_input, 1, 2)

        self.check_fishing_box = QtWidgets.QCheckBox("Check Fishing Status (Every 3m)")
        self.check_fishing_box.setChecked(True)
        self.check_fishing_box.setStyleSheet("color: #d7efe6; font-size: 13px;")
        form.addWidget(self.check_fishing_box, 2, 0, 1, 3)

        layout.addLayout(form)

        cards = QtWidgets.QHBoxLayout()
        cards.setSpacing(12)
        self.fishing_status_card = StatusCard("Fishing Status", "🎣")
        self.fishing_time_card = StatusCard("Time to Eat", "⏱️")
        self.fishing_reset_card = StatusCard("Time to Reset", "⏰")
        cards.addWidget(self.fishing_status_card)
        cards.addWidget(self.fishing_time_card)
        cards.addWidget(self.fishing_reset_card)
        layout.addLayout(cards)

        test_buttons = QtWidgets.QHBoxLayout()
        test_buttons.setSpacing(8)

        self.test_cast_button = QtWidgets.QPushButton("Test Cast (G)")
        self.test_cast_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.test_cast_button.clicked.connect(self._test_press_g)
        test_buttons.addWidget(self.test_cast_button)

        self.test_check_button = QtWidgets.QPushButton("Test Check Fishing")
        self.test_check_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.test_check_button.clicked.connect(self._test_check_fishing)
        test_buttons.addWidget(self.test_check_button)

        self.test_color_button = QtWidgets.QPushButton("Test Color Match")
        self.test_color_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.test_color_button.clicked.connect(self._test_color_match)
        test_buttons.addWidget(self.test_color_button)

        self.test_eat_button = QtWidgets.QPushButton("Test Eat (T)")
        self.test_eat_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.test_eat_button.clicked.connect(self._test_press_t)
        test_buttons.addWidget(self.test_eat_button)

        layout.addLayout(test_buttons)

        layout.addStretch(1)
        return tab

    def _build_new_server_tab(self) -> QtWidgets.QWidget:
        """Build the 'Strawberry (New Server)' tab with auto-eat & auto-trash features."""
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(14)

        # Configuration Card Section
        config_label = QtWidgets.QLabel("Configuration")
        config_label.setStyleSheet("color: #cbd7d0; font-size: 12px; font-weight: 600; letter-spacing: 0.5px;")
        layout.addWidget(config_label)

        form = QtWidgets.QGridLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)

        self.new_server_current_hunger = QtWidgets.QSpinBox()
        self.new_server_current_hunger.setRange(0, 100)
        self.new_server_current_hunger.setValue(100)
        form.addWidget(QtWidgets.QLabel("Current Hunger (%)"), 0, 0)
        form.addWidget(self.new_server_current_hunger, 1, 0)

        self.new_server_eat_threshold = QtWidgets.QSpinBox()
        self.new_server_eat_threshold.setRange(0, 99)
        self.new_server_eat_threshold.setValue(10)
        form.addWidget(QtWidgets.QLabel("Eat at Threshold (%)"), 0, 1)
        form.addWidget(self.new_server_eat_threshold, 1, 1)

        self.new_server_enable_trash = QtWidgets.QCheckBox("Enable Auto-Trash Strawberry")
        self.new_server_enable_trash.setChecked(True)
        self.new_server_enable_trash.setStyleSheet("color: #d7efe6; font-size: 13px;")
        form.addWidget(self.new_server_enable_trash, 2, 0, 1, 2)

        # Strawberry source selection: image search or fixed coordinates
        form.addWidget(QtWidgets.QLabel("Strawberry Source"), 3, 0)
        self.new_server_strawberry_source = QtWidgets.QComboBox()
        self.new_server_strawberry_source.addItems(["Find by Image", "Fixed Position (800,292)"])
        form.addWidget(self.new_server_strawberry_source, 3, 1)

        layout.addLayout(form)

        # Status Cards Section
        status_label = QtWidgets.QLabel("Status Monitor")
        status_label.setStyleSheet("color: #cbd7d0; font-size: 12px; font-weight: 600; letter-spacing: 0.5px;")
        layout.addWidget(status_label)

        cards = QtWidgets.QHBoxLayout()
        cards.setSpacing(12)
        self.new_server_next_meal_card = StatusCard("Next Meal in", "🍽️")
        self.new_server_next_trash_card = StatusCard("Next Trash in", "🗑️")
        self.new_server_status_card = StatusCard("Status", "⚙️")
        cards.addWidget(self.new_server_next_meal_card)
        cards.addWidget(self.new_server_next_trash_card)
        cards.addWidget(self.new_server_status_card)
        layout.addLayout(cards)

        # Test Buttons
        test_label = QtWidgets.QLabel("Debug Tools")
        test_label.setStyleSheet("color: #cbd7d0; font-size: 12px; font-weight: 600; letter-spacing: 0.5px;")
        layout.addWidget(test_label)

        test_buttons = QtWidgets.QHBoxLayout()
        test_buttons.setSpacing(8)

        self.test_eat_new_server = QtWidgets.QPushButton("Test Eat")
        self.test_eat_new_server.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.test_eat_new_server.clicked.connect(self._test_new_server_eat)
        test_buttons.addWidget(self.test_eat_new_server)

        self.test_trash_new_server = QtWidgets.QPushButton("Test Trash Cycle")
        self.test_trash_new_server.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.test_trash_new_server.clicked.connect(self._test_new_server_trash)
        test_buttons.addWidget(self.test_trash_new_server)

        layout.addLayout(test_buttons)
        layout.addStretch(1)
        return tab

    def _apply_palette(self) -> None:
        self.setStyleSheet(
            """
            * {
                font-family: "Segoe UI", "Roboto", "SF Pro Display", sans-serif;
            }
            QMainWindow {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #0a0f0d, stop:1 #0f1512);
            }
            QLabel {
                color: #e8f4ef;
                font-size: 13px;
            }
            QLabel#AppHeader {
                font-size: 26px;
                font-weight: 700;
                color: #f0fff8;
                padding: 12px 0 20px 0;
                letter-spacing: 0.5px;
            }
            QSpinBox, QComboBox {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #151e19, stop:1 #0f1713);
                border: 1.5px solid #1f2b26;
                border-radius: 10px;
                padding: 11px 15px;
                color: #d7efe6;
                font-size: 13px;
                min-height: 22px;
            }
            QSpinBox:hover, QComboBox:hover {
                border-color: #71c5a5;
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #1a2620, stop:1 #141d18);
            }
            QSpinBox:focus, QComboBox:focus {
                border-color: #5ab995;
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #1d2a23, stop:1 #15231d);
                border-width: 2px;
            }
            QComboBox::drop-down {
                border: none;
                padding-right: 10px;
            }
            QComboBox::down-arrow {
                width: 14px;
                height: 14px;
            }
            QPushButton {
                border: none;
                border-radius: 11px;
                padding: 13px 26px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton#StartButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #7dd4b0, stop:1 #5fb894);
                color: #0a1410;
                border: 1px solid rgba(255, 255, 255, 0.1);
            }
            QPushButton#StartButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #6cc4a0, stop:1 #4fa884);
            }
            QPushButton#StartButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #5ab490, stop:1 #439f7e);
            }
            QPushButton#StartButton:disabled {
                background: #1d2a25;
                color: #3a4b44;
                border: none;
            }
            QPushButton#StopButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #d48a8a, stop:1 #b47070);
                color: #0f0f0f;
                border: 1px solid rgba(255, 255, 255, 0.1);
            }
            QPushButton#StopButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #c47a7a, stop:1 #a46060);
            }
            QPushButton#StopButton:disabled {
                background: #241818;
                color: #4f3a3a;
                border: none;
            }
            QPushButton#FinishButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #d9b67b, stop:1 #b89850);
                color: #0f0d09;
                border: 1px solid rgba(255, 255, 255, 0.1);
            }
            QPushButton#FinishButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #c9a66b, stop:1 #a88840);
            }
            QPushButton#FinishButton:disabled {
                background: #2a2418;
                color: #5a4f3a;
                border: none;
            }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #2a3833, stop:1 #1f2b26);
                color: #b8d4c6;
                border: 1px solid rgba(112, 193, 163, 0.2);
                padding: 10px 18px;
                font-size: 12px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #354540, stop:1 #2a3833);
                border-color: rgba(112, 193, 163, 0.4);
                color: #d0e8dc;
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #1f2b26, stop:1 #1a2420);
            }
            QTextEdit#LogBox {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #0d1410, stop:1 #0a0f0d);
                border: 1.5px solid #1f2b26;
                border-radius: 12px;
                font-family: "Cascadia Code", "Consolas", "SF Mono", monospace;
                font-size: 12px;
                padding: 14px;
                color: #c8d6ce;
            }
            QTabWidget::pane {
                border: 1.5px solid #1f2b26;
                border-radius: 12px;
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #131d18, stop:1 #0f1713);
                top: -1px;
            }
            QTabBar::tab {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #1a2420, stop:1 #141d18);
                color: #cbd7d0;
                padding: 12px 28px;
                border-top-left-radius: 10px;
                border-top-right-radius: 10px;
                font-weight: 500;
                font-size: 13px;
                margin-right: 3px;
                border: 1px solid #1f2b26;
                border-bottom: none;
            }
            QTabBar::tab:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #20302a, stop:1 #1a2420);
                color: #f0fff8;
            }
            QTabBar::tab:selected {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #7dd4b0, stop:1 #5fb894);
                color: #0a1410;
                border-color: #70c1a3;
                font-weight: 700;
            }
            QWidget#StatusCard {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #151e19, stop:1 #101812);
                border-radius: 12px;
                border: 1.5px solid rgba(112, 193, 163, 0.15);
            }
            QLabel#StatusCardTitle {
                color: #9cbdae;
                font-size: 10px;
                font-weight: 600;
                letter-spacing: 0.8px;
                text-transform: uppercase;
            }
            QLabel#StatusCardValue {
                color: #f2fff7;
                font-size: 22px;
                font-weight: 700;
            }
        """
        )

    # ------------------------------------------------------------------
    # Bot control handlers
    # ------------------------------------------------------------------
    def start_bot(self) -> None:
        if self.active_mode is not None:
            self.append_log("⚠️ Bot already running. Stop it before starting again.")
            return
        if self.tabs.currentIndex() == 0:
            self._start_duck_bot()
        elif self.tabs.currentIndex() == 1:
            self._start_fishing_bot()
        else:
            self._start_new_server_bot()

    def _start_duck_bot(self) -> None:
        params = {
            "delay": self.duck_delay_input.value(),
            "car1_current": self.car1_current.value(),
            "car1_max": self.car1_max.value(),
            "car2_current": self.car2_current.value(),
            "car2_max": self.car2_max.value(),
            "car3_current": self.car3_current.value(),
            "car3_max": self.car3_max.value(),
        }
        self.duck_worker = DuckBotWorker(params)
        self.duck_worker.log.connect(self.append_log)
        self.duck_worker.update.connect(self.handle_duck_update)
        self.duck_worker.finished.connect(self._on_duck_finished)
        self.duck_worker.start()
        self.active_mode = "duck"
        self._set_running_state(True)
        self.finish_button.setEnabled(True)
        self.append_log("▶️ Duck bot launched.")

    def _start_fishing_bot(self) -> None:
        resolution = self.resolution_combo.currentText()
        worker = FishingWorker(
            check_fishing=self.check_fishing_box.isChecked(),
            resolution_key=resolution,
            current_hunger=self.current_hunger_input.value(),
            eat_threshold=self.threshold_input.value(),
        )
        worker.log.connect(self.append_log)
        worker.status.connect(self._update_fishing_status)
        worker.time_to_eat.connect(self._update_fishing_time)
        worker.time_to_reset.connect(self._update_fishing_reset)
        worker.alert.connect(self._show_alert)
        worker.finished.connect(self._on_fishing_finished)
        self.fishing_worker = worker
        worker.start()
        self.active_mode = "fishing"
        self._set_running_state(True)
        self.finish_button.setEnabled(False)
        self.append_log("🎣 Fishing bot launched.")

    def _start_new_server_bot(self) -> None:
        # Determine strawberry source and fixed coords
        source = self.new_server_strawberry_source.currentText() if hasattr(self, 'new_server_strawberry_source') else "Find by Image"
        fixed = (800, 292) if source.startswith("Fixed") else None

        worker = NewServerWorker(
            current_hunger=self.new_server_current_hunger.value(),
            eat_threshold=self.new_server_eat_threshold.value(),
            enable_trash=self.new_server_enable_trash.isChecked(),
            strawberry_source=source,
            fixed_coords=fixed,
        )
        worker.log.connect(self.append_log)
        worker.status.connect(self._update_new_server_status)
        worker.next_eat.connect(self._update_new_server_next_eat)
        worker.next_trash.connect(self._update_new_server_next_trash)
        worker.finished.connect(self._on_new_server_finished)
        self.new_server_worker = worker
        worker.start()
        self.active_mode = "new_server"
        self._set_running_state(True)
        self.finish_button.setEnabled(False)
        self.append_log("🍓 New Server bot launched.")


    def stop_bot(self) -> None:
        if self.active_mode == "duck" and self.duck_worker:
            self.duck_worker.request_stop()
        elif self.active_mode == "fishing" and self.fishing_worker:
            self.fishing_worker.request_stop()
        elif self.active_mode == "new_server" and self.new_server_worker:
            self.new_server_worker.request_stop()
        else:
            self.append_log("ℹ️ No active bot to stop.")

    def finish_round(self) -> None:
        if self.active_mode == "duck" and self.duck_worker:
            self.duck_worker.request_finish_round()
            self.append_log("🟡 Finish-round request sent.")
        else:
            self.append_log("ℹ️ Finish-round available only for Duck mode.")

    def _set_running_state(self, running: bool) -> None:
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        if self.active_mode == "fishing":
            self.finish_button.setEnabled(False if running else True)

    # ------------------------------------------------------------------
    # Duck signal handlers
    # ------------------------------------------------------------------
    @QtCore.pyqtSlot(str, object)
    def handle_duck_update(self, update_type: str, value):
        if update_type == "next_meal":
            text = str(value)
            color = "#4ade80" if text.upper().startswith("READY") else "#facc15"
            self.duck_next_meal_card.set_value(text, color)
        elif update_type == "server_reset":
            text = str(value)
            color = "#facc15" if "33" in text else "#60a5fa"
            self.duck_server_card.set_value(text, color)
        elif update_type in {"step", "hunger"}:
            self.duck_action_card.set_value(str(value))
        elif update_type == "bot_state" and value == "stopped":
            self._on_duck_finished()

    def _on_duck_finished(self) -> None:
        if self.duck_worker:
            self.duck_worker.deleteLater()
            self.duck_worker = None
        self.active_mode = None
        self._set_running_state(False)
        self.finish_button.setEnabled(False)
        self.append_log("✅ Duck bot finished.")

    # ------------------------------------------------------------------
    # Fishing signal handlers
    # ------------------------------------------------------------------
    def _update_fishing_status(self, text: str) -> None:
        color = "#4ade80" if "🟢" in text else ("#facc15" if "🟡" in text else "#f97316")
        self.fishing_status_card.set_value(text, color)

    def _update_fishing_time(self, text: str) -> None:
        self.fishing_time_card.set_value(text)

    def _update_fishing_reset(self, text: str) -> None:
        self.fishing_reset_card.set_value(text)

    def _on_fishing_finished(self) -> None:
        if self.fishing_worker:
            self.fishing_worker.deleteLater()
            self.fishing_worker = None
        self.active_mode = None
        self._set_running_state(False)
        self.finish_button.setEnabled(False)
        self.append_log("✅ Fishing bot finished.")

    # ------------------------------------------------------------------
    # New Server signal handlers
    # ------------------------------------------------------------------
    def _update_new_server_status(self, text: str) -> None:
        color = "#4ade80" if "ACTIVE" in text else ("#facc15" if "PROGRESS" in text else "#f97316")
        self.new_server_status_card.set_value(text, color)

    def _update_new_server_next_eat(self, text: str) -> None:
        self.new_server_next_meal_card.set_value(text)

    def _update_new_server_next_trash(self, text: str) -> None:
        self.new_server_next_trash_card.set_value(text)

    def _on_new_server_finished(self) -> None:
        if self.new_server_worker:
            self.new_server_worker.deleteLater()
            self.new_server_worker = None
        self.active_mode = None
        self._set_running_state(False)
        self.finish_button.setEnabled(False)
        self.append_log("✅ New Server bot finished.")

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------
    def append_log(self, message: str) -> None:
        self.log_box.append(message)
        self.log_box.verticalScrollBar().setValue(self.log_box.verticalScrollBar().maximum())

    def _show_alert(self, title: str, message: str) -> None:
        QtWidgets.QMessageBox.warning(self, title, message)

    def _test_press_g(self) -> None:
        self.append_log("🧪 Test cast: wait 2s then press G")
        QtCore.QTimer.singleShot(2000, self._do_press_g)

    def _do_press_g(self) -> None:
        try:
            keyboard.press("g")
            time.sleep(0.05)
            keyboard.release("g")
            self.append_log("✅ Sent key: G (keyboard)")
        except Exception as exc:
            self.append_log(f"⚠️ Unable to press G: {exc}")

    def _test_check_fishing(self) -> None:
        self.append_log("🧪 Test check fishing: wait 2s...")
        QtCore.QTimer.singleShot(2000, self._do_check_fishing)

    def _do_check_fishing(self) -> None:
        resolution = self.resolution_combo.currentText()
        from fishing_bot_v2 import RESOLUTION_PROFILES
        profile = RESOLUTION_PROFILES.get(resolution)
        if not profile:
            self.append_log("❌ Invalid resolution selected")
            return
        x, y = profile.check_point
        target = profile.target_color
        try:
            import pyautogui
            actual = pyautogui.pixel(x, y)
            matches = pyautogui.pixelMatchesColor(x, y, target, tolerance=20)
            self.append_log(f"🧪 Check Fishing at ({x},{y})")
            self.append_log(f"   Target RGB: {target}")
            self.append_log(f"   Actual RGB: {actual}")
            if matches:
                self.append_log("   ✅ Status: FISHING ACTIVE")
                self.fishing_status_card.set_value("🟢 Active", "#4ade80")
            else:
                self.append_log("   ❌ Status: NOT FISHING")
                self.fishing_status_card.set_value("🔴 Inactive", "#f97316")
        except Exception as exc:
            self.append_log(f"⚠️ Check failed: {exc}")

    def _test_press_t(self) -> None:
        self.append_log("🧪 Test eat sequence: Opening inventory and eating food...")
        QtCore.QTimer.singleShot(2000, self._do_press_t)

    def _do_press_t(self) -> None:
        """Test the full eating sequence: open inventory + click food."""
        try:
            resolution = self.resolution_combo.currentText()
            from fishing_bot_v2 import RESOLUTION_PROFILES
            
            profile = RESOLUTION_PROFILES.get(resolution)
            if not profile:
                self.append_log("❌ Invalid resolution selected")
                return
            
            # Step 1: Open inventory
            self.append_log("📂 Opening inventory (pressing T)...")
            keyboard.press("t")
            time.sleep(0.05)
            keyboard.release("t")
            time.sleep(3.0)  # Wait for inventory to open
            
            # Step 2: Click food
            if profile.food_position:
                # Use fixed coordinates for 1366x768 (no image needed)
                x, y = profile.food_position
                self.append_log(f"🍖 Clicking food at ({x}, {y})...")
                pyautogui.click(x, y, button="right")
                time.sleep(1.5)  # Wait 1.5 seconds for 1366x768
                pyautogui.click(x, y, button="left")
                time.sleep(0.3)
                self.append_log("✅ Eat sequence completed (fixed position)")
            else:
                # Use image matching for 1920x1080
                import os
                from duck_farm_bot_v2 import IMAGE_PATH
                
                food_image_path = os.path.join(IMAGE_PATH, profile.food_image)
                if not os.path.exists(food_image_path):
                    self.append_log(f"❌ Food image not found: {food_image_path}")
                    return
                
                self.append_log(f"🔍 Looking for food image: {profile.food_image}")
                location = pyautogui.locateOnScreen(food_image_path, confidence=0.82)
                if not location:
                    self.append_log("❌ Food not found on screen")
                    return
                
                center = pyautogui.center(location)
                self.append_log(f"🍖 Clicking food at {center}...")
                pyautogui.click(center, button="right")
                time.sleep(0.2)
                pyautogui.click(center, button="left")
                time.sleep(0.3)
                self.append_log("✅ Eat sequence completed (image match)")
                
        except Exception as exc:
            self.append_log(f"❌ Test eat failed: {exc}")

    def _test_color_match(self) -> None:
        self.append_log("🧪 Testing color match in 2s...")
        QtCore.QTimer.singleShot(2000, self._do_test_color_match)

    def _do_test_color_match(self) -> None:
        resolution = self.resolution_combo.currentText()
        from fishing_bot_v2 import RESOLUTION_PROFILES
        profile = RESOLUTION_PROFILES.get(resolution)
        if not profile:
            self.append_log("❌ Invalid resolution selected")
            return
        
        x, y = profile.check_point
        target = profile.target_color
        
        try:
            import pyautogui
            actual = pyautogui.pixel(x, y)
            match = pyautogui.pixelMatchesColor(x, y, target, tolerance=20)
            
            self.append_log(f"🎨 Color Test at ({x}, {y})")
            self.append_log(f"   Target: {target}")
            self.append_log(f"   Actual: {actual}")
            
            if match:
                self.append_log("   ✅ MATCH: Color is within tolerance.")
            else:
                diff = tuple(abs(t - a) for t, a in zip(target, actual))
                self.append_log(f"   ❌ NO MATCH. Diff: {diff}")
                
        except Exception as exc:
            self.append_log(f"⚠️ Color test failed: {exc}")

    # ------------------------------------------------------------------
    # New Server test methods
    # ------------------------------------------------------------------
    def _test_new_server_eat(self) -> None:
        self.append_log("🧪 Test New Server eat sequence: wait 2s...")
        QtCore.QTimer.singleShot(2000, self._do_test_new_server_eat)

    def _do_test_new_server_eat(self) -> None:
        """Test the eat sequence for New Server mode."""
        try:
            import os
            from new_server_bot import NewServerBot
            
            self.append_log("🍽️ Testing eat sequence...")
            
            # Create a test bot instance
            bot = NewServerBot()
            bot.update_config(
                current_hunger=self.new_server_current_hunger.value(),
                eat_threshold=self.new_server_eat_threshold.value(),
                image_path_root=IMAGE_PATH,
                enable_trash=False,
            )
            
            # Test the eat function
            if bot._eat():
                self.append_log("✅ Eat sequence test passed!")
            else:
                self.append_log("⚠️ Eat sequence test failed - check images exist")
        except Exception as exc:
            self.append_log(f"❌ Eat test error: {exc}")

    def _test_new_server_trash(self) -> None:
        self.append_log("🧪 Test New Server trash cycle: wait 2s...")
        QtCore.QTimer.singleShot(2000, self._do_test_new_server_trash)

    def _do_test_new_server_trash(self) -> None:
        """Test the trash strawberry sequence for New Server mode."""
        try:
            import os
            from new_server_bot import NewServerBot
            
            self.append_log("🗑️ Testing trash strawberry sequence...")
            
            # Create a test bot instance
            bot = NewServerBot()
            bot.update_config(
                current_hunger=100,
                eat_threshold=10,
                image_path_root=IMAGE_PATH,
                enable_trash=True,
            )
            
            # Test the trash function
            if bot._trash_strawberry():
                self.append_log("✅ Trash sequence test passed!")
            else:
                self.append_log("⚠️ Trash sequence test failed - check images exist")
        except Exception as exc:
            self.append_log(f"❌ Trash test error: {exc}")


def main() -> None:
    attr = getattr(QtCore.Qt.ApplicationAttribute, "AA_EnableHighDpiScaling", None)
    if attr is not None:
        QtWidgets.QApplication.setAttribute(attr, True)
    app = QtWidgets.QApplication([])
    window = ProjectAnimalBotUI()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
