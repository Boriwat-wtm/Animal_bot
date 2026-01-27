"""New Server Automation (Strawberry & Food Logic).

Handles automation for a specific server where inventory is ALWAYS OPEN.
Features:
- Auto-Eat (Hunger System): Timer-based with user-configurable threshold
- Auto-Trash Strawberry: Loop every 3 minutes with multi-step image matching
"""

from __future__ import annotations

import os
import threading
import time
from typing import Callable, Optional

import keyboard
import pyautogui

pyautogui.FAILSAFE = True

HUNGER_POINT_MINUTES = 1.05  # 1 minute per % hunger drop
TRASH_STRAWBERRY_INTERVAL = 180  # seconds (3 minutes)
CONFIDENCE = 0.75


class NewServerBot:
    """Automation bot for New Server with open inventory.
    
    Constraints:
    - Do NOT press 'T' to open inventory
    - Do NOT press 'Esc' to close inventory
    - Assumes inventory is always open on screen
    """
    
    def __init__(self, callback: Optional[Callable[[str, object], None]] = None) -> None:
        self.callback = callback
        self.current_hunger = 100
        self.eat_threshold = 10
        self.image_path_root = ""
        self.fixed_strawberry_pos: Optional[tuple[int, int]] = None
        self.next_eat_timestamp = time.time()
        self.next_trash_timestamp = time.time()
        self.stop_event = threading.Event()
        self.running = False
        self.enable_trash = True
        
        # Image asset paths
        self.image_paths = {
            "food": "",
            "confirm": "",
            "strawberry": "",
            "delete": "",
            "max": "",
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def update_config(
        self,
        current_hunger: int,
        eat_threshold: int,
        image_path_root: str,
        enable_trash: bool = True,
        strawberry_fixed_pos: Optional[tuple[int, int]] = None,
    ) -> None:
        """Configure the bot parameters."""
        self.current_hunger = max(0, min(100, current_hunger))
        self.eat_threshold = max(0, min(99, eat_threshold))
        self.image_path_root = image_path_root
        self.enable_trash = enable_trash
        self.fixed_strawberry_pos = strawberry_fixed_pos
        
        # Setup image paths
        self.image_paths = {
            "food": os.path.join(image_path_root, "Sc_Food.png"),
            "confirm": os.path.join(image_path_root, "Sc_Confirm.png"),
            "strawberry": os.path.join(image_path_root, "Sc_Strawberry.png"),
            "delete": os.path.join(image_path_root, "Sc_Delete.png"),
            "max": os.path.join(image_path_root, "Sc_Max.png"),
        }
        
        # Calculate next timestamps
        self.next_eat_timestamp = time.time() + max(
            0.0, (self.current_hunger - self.eat_threshold) * HUNGER_POINT_MINUTES * 60
        )
        self.next_trash_timestamp = time.time()

    def start(self) -> None:
        """Start the automation loop."""
        if self.running:
            self._emit("log", "⚠️ New Server bot already running.")
            return

        self.stop_event.clear()
        self.running = True
        try:
            self._emit("log", f"🍓 New Server bot started · Eat at {self.eat_threshold}%")
            self._emit("log", "Arming in 2s...")
            if self.stop_event.wait(2.0):
                return

            self._emit("log", "✅ Armed. Starting automation loop...")
            self._run_loop()
        finally:
            self.running = False
            self._emit("log", "🛑 New Server bot stopped.")

    def stop(self) -> None:
        """Signal the bot to stop."""
        self.stop_event.set()

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def _run_loop(self) -> None:
        """Main automation loop."""
        while not self.stop_event.is_set():
            current_time = time.time()
            
            # Check if it's time to eat
            if current_time >= self.next_eat_timestamp:
                self._emit("log", "🍽️ Hunger threshold reached. Eating...")
                if self._eat():
                    self.next_eat_timestamp = current_time + (
                        (100 - self.eat_threshold) * HUNGER_POINT_MINUTES * 60
                    )
                    self._emit("log", f"✅ Ate successfully. Next meal in {int((100 - self.eat_threshold) * HUNGER_POINT_MINUTES)} minutes.")
                else:
                    self._emit("log", "⚠️ Failed to eat. Retrying in 30s.")
                    self.next_eat_timestamp = current_time + 30
                
                # Update UI with next eat time
                self._update_eat_timer()
            
            # Check if it's time to trash strawberry
            if self.enable_trash and current_time >= self.next_trash_timestamp:
                self._emit("log", "🗑️ Time to trash strawberry...")
                if self._trash_strawberry():
                    self.next_trash_timestamp = current_time + TRASH_STRAWBERRY_INTERVAL
                    self._emit("log", f"✅ Trashed strawberry. Next trash in {TRASH_STRAWBERRY_INTERVAL // 60}m.")
                else:
                    self._emit("log", "⚠️ Failed to trash strawberry. Retrying in 30s.")
                    self.next_trash_timestamp = current_time + 30
                
                # Update UI with next trash time
                self._update_trash_timer()
            
            # Update status
            self._update_status()
            
            # Small sleep to avoid busy-waiting
            self.stop_event.wait(1.0)

    # ------------------------------------------------------------------
    # Feature A: Auto-Eat
    # ------------------------------------------------------------------
    def _eat(self) -> bool:
        """Execute the eat sequence.
        
        Action Sequence:
        1. Find Sc_Food.png → Right Click
        2. Wait 0.5s
        3. Find Sc_Confirm.png → Left Click
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Step 1: Find and right-click food
            self._emit("log", "  📍 Finding food image...")
            food_pos = self._find_image(self.image_paths["food"])
            if not food_pos:
                self._emit("log", f"  ❌ Image Sc_Food.png not found, skipping step")
                return False
            self._emit("log", f"  🎯 Found food at {food_pos}, right-clicking once then left-clicking...")
            # Right-click the food once, then left-click the same position (no Sc_Use lookup)
            pyautogui.click(food_pos, button="right")
            time.sleep(0.1)
            pyautogui.click(food_pos, button="left")
            time.sleep(0.3)
            
            return True
        except Exception as e:
            self._emit("log", f"  ❌ Eat sequence error: {e}")
            return False

    # ------------------------------------------------------------------
    # Feature B: Auto-Trash Strawberry
    # ------------------------------------------------------------------
    def _trash_strawberry(self) -> bool:
        """Execute the trash strawberry sequence.
        
        Action Sequence:
        1. Find Sc_Strawberry.png → Right Click
        2. Wait 0.5s
        3. Find Sc_Delete.png → Left Click
        4. Wait 0.2s
        5. Find Sc_Max.png → Left Click
        6. Wait 0.2s
        7. Find Sc_Confirm.png → Left Click
        
        Error Handling: If any image not found, skip step and continue
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Step 1: Find and right-click strawberry
            # Either use fixed strawberry position (if provided) or search by image
            if self.fixed_strawberry_pos is not None:
                strawberry_pos = self.fixed_strawberry_pos
                self._emit("log", f"  🎯 Using fixed strawberry position {strawberry_pos}, right-clicking...")
            else:
                self._emit("log", "  📍 Finding strawberry image...")
                strawberry_pos = self._find_image(self.image_paths["strawberry"])
                if not strawberry_pos:
                    self._emit("log", f"  ❌ Image Sc_Strawberry.png not found, skipping step")
                    return False
                self._emit("log", f"  🎯 Found strawberry at {strawberry_pos}, right-clicking...")
            pyautogui.click(strawberry_pos, button="right")
            time.sleep(0.5)
            
            # Step 2: Find and left-click delete
            self._emit("log", "  📍 Finding delete button...")
            delete_pos = self._find_image(self.image_paths["delete"])
            if not delete_pos:
                self._emit("log", f"  ❌ Image Sc_Delete.png not found, skipping step")
                return False
            
            self._emit("log", f"  🎯 Found delete at {delete_pos}, clicking...")
            pyautogui.click(delete_pos, button="left")
            time.sleep(0.2)
            
            # Step 3: Find and left-click max
            self._emit("log", "  📍 Finding max button...")
            max_pos = self._find_image(self.image_paths["max"])
            if not max_pos:
                self._emit("log", f"  ❌ Image Sc_Max.png not found, skipping step")
                return False
            
            self._emit("log", f"  🎯 Found max at {max_pos}, clicking...")
            pyautogui.click(max_pos, button="left")
            time.sleep(0.2)
            
            # Step 4: Find and left-click confirm
            self._emit("log", "  📍 Finding confirm button...")
            confirm_pos = self._find_image(self.image_paths["confirm"])
            if not confirm_pos:
                self._emit("log", f"  ❌ Image Sc_Confirm.png not found, skipping step")
                return False
            
            self._emit("log", f"  🎯 Found confirm at {confirm_pos}, clicking...")
            pyautogui.click(confirm_pos, button="left")
            time.sleep(0.2)
            
            return True
        except Exception as e:
            self._emit("log", f"  ❌ Trash sequence error: {e}")
            return False

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _find_image(self, template_path: str) -> Optional[tuple[int, int]]:
        """Find image on screen and return center position.
        
        Args:
            template_path: Full path to template image
        
        Returns:
            (x, y) center of found image or None
        """
        if not os.path.exists(template_path):
            return None
        
        try:
            location = pyautogui.locateOnScreen(template_path, confidence=CONFIDENCE)
            if location:
                return pyautogui.center(location)
            return None
        except Exception as e:
            self._emit("log", f"    ⚠️ Image search error: {e}")
            return None

    def _update_eat_timer(self) -> None:
        """Update the next eat time display."""
        time_until_eat = max(0, self.next_eat_timestamp - time.time())
        minutes, seconds = divmod(int(time_until_eat), 60)
        self._emit("next_eat", f"{minutes:02d}:{seconds:02d}")

    def _update_trash_timer(self) -> None:
        """Update the next trash time display."""
        if not self.enable_trash:
            self._emit("next_trash", "DISABLED")
            return
        
        time_until_trash = max(0, self.next_trash_timestamp - time.time())
        minutes, seconds = divmod(int(time_until_trash), 60)
        self._emit("next_trash", f"{minutes:02d}:{seconds:02d}")

    def _update_status(self) -> None:
        """Update the current status."""
        current_time = time.time()
        
        if current_time >= self.next_eat_timestamp:
            status = "🔴 HUNGRY - EATING"
        elif current_time >= self.next_trash_timestamp and self.enable_trash:
            status = "🟡 TRASH IN PROGRESS"
        else:
            status = "🟢 ACTIVE"
        
        self._emit("status", status)

    def _emit(self, kind: str, payload: object) -> None:
        """Emit a callback event."""
        if self.callback:
            self.callback(kind, payload)
