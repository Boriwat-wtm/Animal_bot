"""Fishing automation logic module (UI-agnostic).

Implements strict action→verify flow for casting, inventory handling, and recovery.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

import keyboard
import pyautogui

pyautogui.FAILSAFE = True

COLOR_TOLERANCE = 20
HUNGER_POINT_MINUTES = 1.05
FISHING_CHECK_INTERVAL = 180  # seconds
RECAST_ATTEMPTS = 3
SERVER_RESET_TIMES = [(12, 0), (18, 0)]  # Server reset at 12:00 and 18:00
STOP_BEFORE_RESET_MINUTES = 4  # Stop bot 4 minutes before reset


@dataclass(frozen=True)
class ResolutionProfile:
    key: str
    check_point: tuple[int, int]
    target_color: tuple[int, int, int]
    food_image: str
    food_position: Optional[tuple[int, int]] = None


RESOLUTION_PROFILES = {
    "1920x1080": ResolutionProfile(
        key="1920x1080",
        check_point=(960, 1062),
        target_color=(14, 55, 77),  # #0E374D
        food_image="Inventory_Salad.png",
        food_position=None,
    ),
    "1366x768": ResolutionProfile(
        key="1366x768",
        check_point=(683, 755),
        target_color=(13, 54, 76),
        food_image="",  # Not used for 1366x768
        food_position=(537, 236),
    ),
}


class FishingBot:
    def __init__(self, callback: Optional[Callable[[str, object], None]] = None) -> None:
        self.callback = callback
        self.profile: ResolutionProfile | None = None
        self.current_hunger = 100
        self.eat_threshold = 10
        self.food_image_path = ""
        self.next_eat_timestamp = time.time()
        self.next_monitor_timestamp = time.time()
        self.stop_event = threading.Event()
        self.running = False
        self.check_fishing = True

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def update_config(self, resolution: str, current_hunger: int, threshold: int, image_path_root: str, check_fishing: bool = True) -> None:
        profile = RESOLUTION_PROFILES.get(resolution)
        if not profile:
            raise ValueError(f"Unknown resolution profile: {resolution}")

        self.profile = profile
        self.current_hunger = max(0, min(100, current_hunger))
        self.eat_threshold = max(0, min(99, threshold))
        self.check_fishing = check_fishing
        self.food_image_path = os.path.join(image_path_root, profile.food_image)
        self.next_eat_timestamp = time.time() + max(
            0.0, (self.current_hunger - self.eat_threshold) * HUNGER_POINT_MINUTES * 60
        )
        self.next_monitor_timestamp = time.time()

    def start(self) -> None:
        if self.running:
            self._emit("log", "⚠️ Fishing bot already running.")
            return
        if not self.profile:
            raise RuntimeError("Config not set. Call update_config first.")

        self.stop_event.clear()
        self.running = True
        try:
            self._emit(
                "log",
                f"Fishing bot started · Resolution {self.profile.key} · Eat at {self.eat_threshold}%",
            )
            self._emit("log", "Arming in 2s...")
            if self.stop_event.wait(2.0):
                return
            self._start_sequence()
            self.next_monitor_timestamp = time.time() + FISHING_CHECK_INTERVAL
            while not self.stop_event.is_set():
                now = time.time()
                
                # Check server reset time
                should_stop, reset_time = self._is_near_server_reset()
                if should_stop:
                    self._emit("log", f"⏰ Approaching server reset at {reset_time}. Auto-stopping bot...")
                    self._emit("status", "⏸️ Auto-Stopped")
                    self._emit(
                        "alert",
                        ("Server Reset Soon", f"บอทหยุดอัตโนมัติเนื่องจากใกล้ถึงเวลารีเซิร์ฟเวอร์ ({reset_time})\nกรุณารอจนกว่าเซิร์ฟเวอร์จะรีเซ็ตเสร็จแล้วเริ่มบอทใหม่")
                    )
                    break
                
                if now >= self.next_eat_timestamp:
                    self._emit("log", "Hunger Threshold Reached. Eating...")
                    self._eat_food_sequence()
                    self.next_eat_timestamp = time.time() + (100 - self.eat_threshold) * HUNGER_POINT_MINUTES * 60
                else:
                    remaining = max(0.0, self.next_eat_timestamp - now)
                    self._emit("time_to_eat", self._format_minutes(remaining))

                # Update time to next server reset
                seconds_to_reset = self._seconds_until_next_reset()
                self._emit("time_to_reset", self._format_hours_minutes(seconds_to_reset))

                if now >= self.next_monitor_timestamp:
                    if self.check_fishing:
                        if self._is_fishing_active():
                            self._emit("status", "🟢 Active")
                            self._emit("log", "Status: Fishing OK")
                            self.next_monitor_timestamp = now + FISHING_CHECK_INTERVAL
                        else:
                            if not self._recover_fishing():
                                self._emit("status", "🔴 Stopped")
                                self._emit(
                                    "alert",
                                    ("Fishing Stopped", "ไม่สามารถกู้คืนสถานะการตกปลาได้หลังจาก 3 ครั้ง"),
                                )
                                break
                            self.next_monitor_timestamp = time.time() + FISHING_CHECK_INTERVAL
                    else:
                        # If check is disabled, just update timestamp to skip for another interval
                        self.next_monitor_timestamp = now + FISHING_CHECK_INTERVAL
                time.sleep(0.2)
        finally:
            self.stop_event.set()
            self.running = False

    def stop(self) -> None:
        self.stop_event.set()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _format_minutes(self, seconds: float) -> str:
        seconds = max(0, int(seconds))
        mins, secs = divmod(seconds, 60)
        return f"{mins:02d}:{secs:02d}"

    def _format_hours_minutes(self, seconds: float) -> str:
        """Format seconds as hours and minutes (e.g., '0h 3m')."""
        seconds = max(0, int(seconds))
        hours, remainder = divmod(seconds, 3600)
        minutes = remainder // 60
        return f"{hours}h {minutes}m"

    def _seconds_until_next_reset(self) -> int:
        """Calculate seconds until the next server reset (12:00 or 18:00)."""
        now = time.localtime()
        current_seconds = now.tm_hour * 3600 + now.tm_min * 60 + now.tm_sec
        
        min_seconds_until_reset = float('inf')
        
        for reset_hour, reset_min in SERVER_RESET_TIMES:
            reset_seconds = reset_hour * 3600 + reset_min * 60
            
            if reset_seconds > current_seconds:
                # Reset is later today
                seconds_until = reset_seconds - current_seconds
            else:
                # Reset is tomorrow
                seconds_until = (24 * 3600) - current_seconds + reset_seconds
            
            min_seconds_until_reset = min(min_seconds_until_reset, seconds_until)
        
        return int(min_seconds_until_reset)

    def _is_near_server_reset(self) -> tuple[bool, str]:
        """Check if current time is within STOP_BEFORE_RESET_MINUTES of any server reset time.
        Returns (should_stop, reset_time_str)
        """
        now = time.localtime()
        current_hour = now.tm_hour
        current_min = now.tm_min
        
        for reset_hour, reset_min in SERVER_RESET_TIMES:
            # Calculate minutes until reset
            reset_minutes_total = reset_hour * 60 + reset_min
            current_minutes_total = current_hour * 60 + current_min
            
            # Handle day wraparound
            if reset_minutes_total < current_minutes_total:
                reset_minutes_total += 24 * 60
            
            minutes_until_reset = reset_minutes_total - current_minutes_total
            
            if 0 <= minutes_until_reset <= STOP_BEFORE_RESET_MINUTES:
                reset_time_str = f"{reset_hour:02d}:{reset_min:02d}"
                return True, reset_time_str
        
        return False, ""

    def _emit(self, kind: str, payload: object) -> None:
        if self.callback:
            try:
                self.callback(kind, payload)
            except Exception:
                # UI should not break bot loop
                pass

    def _log(self, message: str) -> None:
        timestamp = time.strftime("%H:%M:%S")
        self._emit("log", f"[{timestamp}] {message}")

    def _start_sequence(self) -> None:
        self._press_key("g")
        time.sleep(3.0)
        self._press_key("down")
        self._press_key("enter")
        time.sleep(3.0)
        if not self._is_fishing_active():
            self._log(
                "⚠️ Could not verify fishing after initial cast. Assuming active and continuing (already fishing?)."
            )
        else:
            self._log("Initial cast OK. Fishing active.")
        self._press_key("t")
        time.sleep(2.0)

    def _verify_inventory_open(self) -> bool:
        # For resolutions using fixed coordinates, assume inventory is open
        if self.profile and self.profile.food_position:
            return True
        
        if not os.path.exists(self.food_image_path):
            self._log(f"⚠️ Food image missing: {self.food_image_path}")
            return False
        try:
            return pyautogui.locateOnScreen(self.food_image_path, confidence=0.82) is not None
        except Exception as exc:
            self._log(f"❌ locateOnScreen failed: {exc}")
            return False

    def _open_inventory_with_verify(self, attempts: int = 3, wait_seconds: float = 5.0) -> bool:
        self._log("Opening Inventory...")
        for _ in range(attempts):
            if self.stop_event.is_set():
                return False
            self._press_key("t")
            if self.stop_event.wait(wait_seconds):
                return False
            if self._verify_inventory_open():
                self._log("✅ Inventory Open.")
                return True
            self._log("Inventory not detected. Retrying...")
        return False

    def _eat_food_sequence(self) -> None:
        if not self._open_inventory_with_verify(attempts=2, wait_seconds=5.0):
            self._log("❌ Cannot open inventory. Skipping eat.")
            return
        if self._consume_food_image():
            self._log("Ate Food successfully.")
            return
        self._log("Error: Food not found! Retrying once...")
        if self.stop_event.wait(0.5):
            return
        if not self._open_inventory_with_verify(attempts=1, wait_seconds=5.0):
            self._log("❌ Cannot reopen inventory for retry.")
            return
        if self._consume_food_image():
            self._log("Ate Food successfully (after retry).")
        else:
            self._log("❌ Error: Food not found after retry. Please restock food items.")

    def _consume_food_image(self) -> bool:
        # Use fixed coordinates if specified for this resolution
        if self.profile and self.profile.food_position:
            x, y = self.profile.food_position
            try:
                pyautogui.click(x, y, button="right")
                time.sleep(1.5)  # Wait 1 second for 1366x768
                pyautogui.click(x, y, button="left")
                time.sleep(0.3)
                return True
            except Exception as exc:
                self._log(f"❌ Click failed at ({x}, {y}): {exc}")
                return False
        
        # Use image matching for other resolutions
        if not os.path.exists(self.food_image_path):
            self._log(f"⚠️ Food image missing: {self.food_image_path}")
            return False
        try:
            location = pyautogui.locateOnScreen(self.food_image_path, confidence=0.82)
        except Exception as exc:
            self._log(f"❌ locateOnScreen failed: {exc}")
            return False
        if not location:
            return False
        center = pyautogui.center(location)
        pyautogui.click(center, button="right")
        time.sleep(0.2)
        pyautogui.click(center, button="left")
        time.sleep(0.3)
        return True

    def _recover_fishing(self) -> bool:
        self._log("⚠️ Status Mismatch. Closing Inventory...")
        self._emit("status", "🟡 Recovering")

        # Phase 1: Close Inventory
        self._press_key("esc")
        if self.stop_event.wait(5.0):
            return True
        if self._verify_inventory_open():
            self._press_key("esc")
            if self.stop_event.wait(5.0):
                return True

        # Phase 2: Cast Rod (max RECAST_ATTEMPTS)
        self._log("Casting Rod...")
        cast_success = False
        for _ in range(RECAST_ATTEMPTS):
            if self.stop_event.is_set():
                return True
            self._press_key("g")
            if self.stop_event.wait(5.0):
                return True
            if self._is_fishing_active():
                cast_success = True
                break
            self._log("❌ Recast failed. Retrying...")

        if not cast_success:
            return False

        # Phase 3: Open Inventory (verify)
        if not self._open_inventory_with_verify(attempts=3, wait_seconds=5.0):
            return False

        self._log("✅ Recovery Complete. Inventory Open.")
        self._emit("status", "🟢 Active")
        return True

    def _is_fishing_active(self) -> bool:
        if not self.profile:
            return False
        x, y = self.profile.check_point
        target = self.profile.target_color
        try:
            return pyautogui.pixelMatchesColor(x, y, target, tolerance=COLOR_TOLERANCE)
        except Exception as exc:
            self._log(f"⚠️ Unable to read pixel color: {exc}")
            return False

    def _press_key(self, key: str) -> None:
        try:
            keyboard.press(key)
            time.sleep(0.05)
            keyboard.release(key)
            time.sleep(0.1)
        except Exception as exc:
            self._log(f"⚠️ Unable to press {key}: {exc}")
