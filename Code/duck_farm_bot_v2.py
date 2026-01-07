"""
🦆 Duck Farm Auto Bot Pro v2.0
โปรแกรมฟาร์มเป็ดอัตโนมัติ สำหรับ FiveM
ระบบให้อาหารทุก 105 นาที (จับเวลา)

คุณสมบัติ:
- UI สวยงาม แสดงสถานะแบบ Real-time
- ระบบให้อาหารอัตโนมัติ (จับเวลา 105 นาที)
- ใช้ keyboard library (ทำงานกับเกมได้ดี)
- รองรับความละเอียด 1920x1080 (16:9)
"""

import os
import sys
import time
import threading
from datetime import datetime, timedelta
import pyautogui
import cv2
import numpy as np
import keyboard
from PIL import ImageGrab

# =============================================================================
# ตั้งค่าหลัก (GLOBAL CONFIGURATION)
# =============================================================================

RESOLUTION = (1920, 1080)


def resource_path(relative_path):
    """Return absolute path for bundled resources (supports PyInstaller)."""
    if hasattr(sys, "_MEIPASS"):
        base_path = sys._MEIPASS  # type: ignore[attr-defined]
    else:
        base_path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    return os.path.join(base_path, relative_path)


IMAGE_PATH = resource_path("PhotoUse")
CONFIDENCE = 0.75  # ค่าความแม่นยำในการตรวจจับรูป (0.7-0.9)
GAME_FOCUS_POINT = (960, 540)  # จุดกลางหน้าจอสำหรับโฟกัสเกม
CAR1_CENTER = ((425 + 633) // 2, (312 + 482) // 2)
CAR2_CENTER = ((635 + 843) // 2, (321 + 481) // 2)
CAR3_CENTER = (961, 390)
OPEN_TRUNK_REGION = (1286, 722, 204, 103)
OPEN_TRUNK_CENTER = (OPEN_TRUNK_REGION[0] + OPEN_TRUNK_REGION[2] // 2,
                     OPEN_TRUNK_REGION[1] + OPEN_TRUNK_REGION[3] // 2)
INVENTORY_REGION = (423, 296, 96, 101)
TRUNK_REGION = (1052, 446, 76, 95)
INVENTORY_CENTER = (INVENTORY_REGION[0] + INVENTORY_REGION[2] // 2,
                    INVENTORY_REGION[1] + INVENTORY_REGION[3] // 2)
TRUNK_CENTER = (TRUNK_REGION[0] + TRUNK_REGION[2] // 2,
                TRUNK_REGION[1] + TRUNK_REGION[3] // 2)
MAX_TRANSFER_ATTEMPTS = 10

CAR1_CAPACITY = 10
CAR2_CAPACITY = 3
CAR3_CAPACITY = 5

# ระบบให้อาหารแบบจับเวลา (ทุก 105 นาที)
HUNGER_INTERVAL_SECONDS = 105 * 60
STEP6_WAIT_SECONDS = 31 * 60 + 30  # รอ 31 นาที 30 วินาที ในขั้นตอนที่ 6
EATING_STAND_TIME = 10

# รายการไฟล์รูปภาพทั้งหมด
ASSETS_CONFIG = {
    # ขั้นตอนที่ 2
    'add_animals': 'Add_Animals.png',
    'shop_pets_menu': 'AnimalsShop_Peds_Menu.png',
    'shop_foods_menu': 'AnimalsShop_Foods_Menu.png',
    
    # ขั้นตอนที่ 3
    'tab_peds': 'AnimalsShop_Mode_Peds.png',
    'spawn_btn': 'AnimalsShop_Mode_Peds_Spawn.png',
    'limit_full': 'Full_Peds_Limit.png',
    
    # ขั้นตอนที่ 4
    'tab_foods': 'AnimalsShop_Mode_Foods.png',
    'food_page': 'AnimalsShop_Mode_Peds_FoodItem.png',
    'food_input': 'AnimalsShop_Mode_Peds_FoodItem_Num.png',
    'purchase_btn': 'AnimalsShop_Mode_Peds_FoodItem_Purchase.png',
    
    # ขั้นตอนที่ 5
    'auto_speed_off': 'Off_Auto_Speed.png',
    'auto_speed_on': 'On_Auto_Speed.png',
    
    # ขั้นตอนที่ 6
    'duck_mature': 'Duck_Mature.png',
    'car_duck': 'Car_Duck.png',
    
    # ขั้นตอนที่ 7
    'car_menu': 'Car_Menu.png',
    'car_transfer': 'Car_Tranfrem.png',
    'car_max': 'Car_Max.png',
    'car_confirm': 'Car_Confirm.png',
    
    # ระบบความหิว
    'inv_salad': 'Inventory_Salad.png',
    'inv_salad_use': 'Inventory_Salad_Use.png',
    'inv_salad_use_color': 'Inventory_Salad_UseColor.png',
}

# สร้าง path เต็มสำหรับไฟล์รูปทั้งหมด
ASSETS = {key: os.path.join(IMAGE_PATH, filename) 
          for key, filename in ASSETS_CONFIG.items()}

# ไม่มีรายการรูปความหิวนอกเหนือจากสลัดแล้ว
# =============================================================================
# ตัวช่วยตรวจจับรูปภาพ (IMAGE DETECTOR)
# =============================================================================

class ImageDetector:
    """ระบบตรวจจับรูปภาพบนหน้าจอด้วย OpenCV"""
    
    @staticmethod
    def find_image(template_path, region=None, confidence=CONFIDENCE):
        """
        ค้นหารูปภาพบนหน้าจอ
        
        Args:
            template_path: ตำแหน่งไฟล์รูปต้นฉบับ
            region: พื้นที่ค้นหา (x, y, width, height) - ถ้าไม่ระบุจะค้นหาทั้งหน้าจอ
            confidence: ค่าความแม่นยำ (0-1)
        
        Returns:
            (x, y) ตำแหน่งกึ่งกลางของรูปที่เจอ หรือ None ถ้าไม่เจอ
        """
        try:
            # จับภาพหน้าจอ
            if region:
                x, y, w, h = region
                screenshot = ImageGrab.grab(bbox=(x, y, x + w, y + h))
            else:
                screenshot = ImageGrab.grab()
            
            # แปลงเป็นรูปแบบ OpenCV
            screenshot_cv = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
            template = cv2.imread(template_path)
            
            if template is None:
                return None
            
            # จับคู่รูปภาพ
            result = cv2.matchTemplate(screenshot_cv, template, cv2.TM_CCOEFF_NORMED)
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
            
            if max_val >= confidence:
                # คำนวณตำแหน่งกึ่งกลาง
                h, w = template.shape[:2]
                center_x = max_loc[0] + w // 2
                center_y = max_loc[1] + h // 2
                
                # ปรับตำแหน่งถ้ามีการกำหนด region
                if region:
                    center_x += region[0]
                    center_y += region[1]
                
                return (center_x, center_y)
            
            return None
            
        except Exception as e:
            print(f"❌ Error finding image {template_path}: {e}")
            return None
    
    @staticmethod
    def wait_for_image(template_path, timeout=5, region=None, confidence=CONFIDENCE):
        """รอจนกว่าจะเจอรูปหรือหมดเวลา"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            pos = ImageDetector.find_image(template_path, region, confidence)
            if pos:
                return pos
            time.sleep(0.3)
        return None


# =============================================================================
# ระบบฟาร์มเป็ดอัตโนมัติ (DUCK FARM BOT)
# =============================================================================

class DuckFarmBot:
    """ระบบควบคุมการฟาร์มเป็ดอัตโนมัติ"""

    STEP_TITLES = {
        1: "ขั้นตอนที่ 1: เปิดเมนู",
        2: "ขั้นตอนที่ 2: เปิดร้านค้า",
        3: "ขั้นตอนที่ 3: เรียกเป็ด",
        4: "ขั้นตอนที่ 4: ซื้ออาหาร",
        5: "ขั้นตอนที่ 5: เปิด Auto Speed",
        6: "ขั้นตอนที่ 6: รอเป็ดโต",
        7: "ขั้นตอนที่ 7: เก็บใส่รถ",
    }
    STEP_STATE_KEYS = {
        1: "OPEN_MENU",
        2: "SHOP_MENU",
        3: "SHOP_PEDS",
        4: "SHOP_FOOD",
        5: "AUTO_SPEED",
        6: "WAIT_GROW",
        7: "GARAGE_TRUNK",
    }
    SHOP_STATE_GROUP = {"OPEN_MENU", "SHOP_MENU", "SHOP_PEDS", "SHOP_FOOD", "AUTO_SPEED"}
    
    def __init__(self, gui_callback=None, log_callback=None, status_callback=None):
        self.running = False
        self.paused = False
        self.gui_callback = gui_callback
        self.log_callback = log_callback or gui_callback
        self.status_callback = status_callback
        self._worker_thread = None
        self.auto_speed_enabled = False  # เช็คว่าเปิด Auto Speed แล้วหรือยัง
        self.current_step = "รอเริ่มงาน"
        self.state_lock = threading.Lock()
        self.step_busy = threading.Event()
        self.current_step_index = 0
        self.last_state = "IDLE"
        self.last_meal_time = time.time()
        self.next_meal_time = datetime.now()
        self.next_meal_text = "--:--"
        self.inventory_duck_warning_logged = False
        self.hunger_interrupt_active = False
        self.stop_after_round_flag = False
        self.car1_max_rounds = CAR1_CAPACITY
        self.car2_max_rounds = CAR2_CAPACITY
        self.car3_max_rounds = CAR3_CAPACITY
        self.car1_current_round = 0
        self.car2_current_round = 0
        self.car3_current_round = 0
        self.garage_status_text = (
            f"Car 1: 0/{self.car1_max_rounds} | "
            f"Car 2: 0/{self.car2_max_rounds} | "
            f"Car 3: 0/{self.car3_max_rounds}"
        )
        self.server_reset_text = "--:--:--"
        self.server_reset_warning_issued = False
        self.update_next_meal_display()
        self.update_garage_status()
        
    def log(self, message):
        """แสดง log ใน GUI"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_msg = f"[{timestamp}] {message}"
        print(log_msg)
        if self.gui_callback:
            self.gui_callback('log', log_msg)
    
    def update_status(self, step=None, hunger=None, time_remaining=None):
        """อัพเดทสถานะใน GUI"""
        if self.gui_callback:
            if step:
                self.current_step = step
                self.gui_callback('step', step)
            if hunger:
                self.gui_callback('hunger', hunger)
            if time_remaining is not None:
                self.gui_callback('time', time_remaining)
            self.gui_callback('next_meal', self.next_meal_text)

    def update_garage_status(self):
        status = (
            f"Car 1: {self.car1_current_round}/{self.car1_max_rounds} | "
            f"Car 2: {self.car2_current_round}/{self.car2_max_rounds} | "
            f"Car 3: {self.car3_current_round}/{self.car3_max_rounds}"
        )

        occupancy_flags = []
        if self.car1_max_rounds > 0:
            occupancy_flags.append(self.car1_current_round >= self.car1_max_rounds)
        if self.car2_max_rounds > 0:
            occupancy_flags.append(self.car2_current_round >= self.car2_max_rounds)
        if self.car3_max_rounds > 0:
            occupancy_flags.append(self.car3_current_round >= self.car3_max_rounds)

        if occupancy_flags and all(occupancy_flags):
            status += " (FULL)"
        self.garage_status_text = status
        if self.gui_callback:
            self.gui_callback('garage', self.garage_status_text)

    def reset_garage_rounds(self):
        self.car1_current_round = 0
        self.car2_current_round = 0
        self.car3_current_round = 0
        self.update_garage_status()

    def update_server_reset_display(self, remaining=None, next_reset=None):
        now = datetime.now()
        if remaining is None or next_reset is None:
            next_reset = self._get_next_reset_datetime(now)
            remaining = next_reset - now
        total_seconds = max(0, int(remaining.total_seconds()))
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        text = f"{hours:02d}:{minutes:02d}:{seconds:02d} (next {next_reset.strftime('%H:%M')})"
        self.server_reset_text = text
        if self.gui_callback:
            self.gui_callback('server_reset', text)
        return remaining

    @staticmethod
    def _get_next_reset_datetime(reference):
        """Return the next server reset (12:00 or 18:00) from a reference time."""
        reset_hours = (12, 18)
        today = reference.date()
        midnight = datetime.combine(today, datetime.min.time())

        for hour in reset_hours:
            candidate = midnight.replace(hour=hour)
            if candidate >= reference:
                return candidate

        # ถ้าเลย 18:00 ของวันปัจจุบัน ให้ใช้ 12:00 ของวันถัดไป
        next_day = midnight + timedelta(days=1)
        return next_day.replace(hour=12)

    def check_server_safety(self):
        now = datetime.now()
        next_reset = self._get_next_reset_datetime(now)
        remaining = self.update_server_reset_display(next_reset - now, next_reset)
        if remaining <= timedelta(minutes=33):
            if not self.server_reset_warning_issued:
                self.log("Server Reset approaching. Not starting new round.")
                self.server_reset_warning_issued = True
                self.quit_game()
            self.running = False
            return False
        self.server_reset_warning_issued = False
        return True

    @staticmethod
    def _format_seconds(seconds):
        seconds = max(0, int(seconds))
        mins, secs = divmod(seconds, 60)
        hours, mins = divmod(mins, 60)
        if hours:
            return f"{hours:02d}:{mins:02d}:{secs:02d}"
        return f"{mins:02d}:{secs:02d}"

    def update_next_meal_display(self):
        if not self.next_meal_time:
            text = "--:--:--"
        else:
            now = datetime.now()
            if now >= self.next_meal_time:
                text = "READY"
            else:
                text = self.next_meal_time.strftime("%H:%M:%S")
        self.next_meal_text = text
        if self.gui_callback:
            self.gui_callback('next_meal', text)
    
    def safe_click(self, x, y, delay=0.5, force=False):
        """คลิกเมาส์พร้อมเช็คสถานะ"""
        while self.paused and not force:
            time.sleep(0.1)
        if not self.running and not force:
            return False
        pyautogui.click(x, y)
        time.sleep(delay)
        return True
    
    def safe_press(self, key, delay=0.5, hold_time=0.15, repeat=1, force=False):
        """กดปุ่มพร้อมเช็คสถานะ (รองรับการกดค้างและกดซ้ำ)"""
        while self.paused and not force:
            time.sleep(0.1)
        if not self.running and not force:
            return False
        for _ in range(repeat):
            keyboard.press(key)
            time.sleep(hold_time)
            keyboard.release(key)
            time.sleep(delay)
        return True
    
    def safe_write(self, text, delay=0.3, force=False):
        """พิมพ์ข้อความ"""
        while self.paused and not force:
            time.sleep(0.1)
        if not self.running and not force:
            return False
        keyboard.write(text)
        time.sleep(delay)
        return True
    
    def focus_game_window(self):
        """คลิกกลางหน้าจอเพื่อดึงโฟกัสกลับมาที่เกม"""
        self.log("🎯 โฟกัสหน้าต่างเกม")
        pyautogui.click(GAME_FOCUS_POINT[0], GAME_FOCUS_POINT[1])
        time.sleep(0.2)
    
    def get_region_brightness(self, region):
        """วัดความสว่างเฉลี่ยของพื้นที่บนหน้าจอ"""
        x, y, w, h = region
        img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
        gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
        return float(np.mean(gray))

    
    def safe_drag(self, start, end, duration=0.4, force=False):
        """ลากเมาส์จากจุดหนึ่งไปอีกจุด"""
        while self.paused and not force:
            time.sleep(0.1)
        if not self.running and not force:
            return False
        pyautogui.moveTo(start[0], start[1], duration=0.2)
        pyautogui.dragTo(end[0], end[1], duration=duration, button='left')
        time.sleep(0.3)
        return True
    
    def drag_inventory_to_trunk(self, start_pos=None):
        """ลากเป็ดจากช่องอินเวนทอรีไปท้ายรถ"""
        start = start_pos or INVENTORY_CENTER
        self.log(f"   🐥 ลากเป็ดจาก {start} ไปท้ายรถ")
        return self.safe_drag(start, TRUNK_CENTER, duration=0.4)

    def get_duck_inventory_position(self):
        """หาตำแหน่งเป็ดในช่องอินเวนทอรีเพื่อกดลาก"""
        duck_pos = ImageDetector.find_image(
            ASSETS['car_duck'], region=INVENTORY_REGION, confidence=0.7
        )
        if not duck_pos:
            duck_pos = ImageDetector.find_image(
                ASSETS['duck_mature'], region=INVENTORY_REGION, confidence=0.68
            )
        if duck_pos:
            self.inventory_duck_warning_logged = False
            return duck_pos
        if not self.inventory_duck_warning_logged:
            self.log("   ℹ️ ไม่พบไอคอนเป็ดในช่องอินเวนทอรี")
            self.inventory_duck_warning_logged = True
        return None

    def process_transfer_dialog(self):
        """จัดการหน้าต่างโอนของ (กด Max และ Confirm)"""
        self.log("   🔹 7.6 ตั้งค่าโอน: กด Max และ Confirm")
        max_pos = ImageDetector.wait_for_image(ASSETS['car_max'], timeout=2)
        if max_pos and not self.safe_click(max_pos[0], max_pos[1], 0.6):
            return False
        time.sleep(0.5)
        confirm_pos = ImageDetector.wait_for_image(ASSETS['car_confirm'], timeout=2)
        if confirm_pos:
            return self.safe_click(confirm_pos[0], confirm_pos[1], 0.8)
        self.log("   ⚠️ ไม่เจอปุ่ม Confirm")
        return False
    
    def transfer_ducks_to_trunk(self):
        """ย้ายเป็ดไปท้ายรถสูงสุด 10 ครั้ง"""
        transferred = False
        ducks_detected = False
        for idx in range(MAX_TRANSFER_ATTEMPTS):
            duck_pos = self.get_duck_inventory_position()
            if not duck_pos:
                if ducks_detected:
                    self.log("   ℹ️ เป็ดถูกย้ายครบแล้ว - หยุดลาก")
                else:
                    self.log("   ⚠️ ไม่เจอเป็ดให้ย้ายเลย")
                break
            ducks_detected = True
            self.log(f"   🔁 7.5 ลากเป็ดรอบที่ {idx + 1}")
            if not self.drag_inventory_to_trunk(start_pos=duck_pos):
                return transferred
            transfer_window = ImageDetector.wait_for_image(ASSETS['car_transfer'], timeout=3)
            if not transfer_window:
                self.log("   ℹ️ ไม่พบหน้าต่างโอน - กด Esc แล้วไปขั้นตอน 7.7")
                self.safe_press('esc', 0.5)
                return True
            if not self.process_transfer_dialog():
                return False
            transferred = True
        return transferred
    
    def refresh_shop_ui_for_garage(self, rounds=1):
        """ทำขั้นตอนที่ 2 เพื่อรีเฟรช UI ก่อนลองเปิดโรงรถใหม่"""
        self.log(f"🔁 รีเฟรช UI ด้วยขั้นตอนที่ 2 จำนวน {rounds} รอบ")
        for current_round in range(1, rounds + 1):
            self.log(f"   🔄 รอบรีเฟรช {current_round}/{rounds}")
            if not self.step_1_open_menu():
                break
            self.step_2_open_shop()
            self.safe_press('esc', 0.8)
        self.safe_press('esc', 0.5)
        self.update_status(step="ขั้นตอนที่ 7: เก็บใส่รถ")
    
    def quit_game(self):
        """กด F8 -> quit -> Enter"""
        self.log("🚪 กำลังออกจากเกมตามเงื่อนไข")
        self.safe_press('f8', 0.5)
        time.sleep(0.4)
        keyboard.write("quit")
        time.sleep(0.2)
        self.safe_press('enter', 0.5)
    
    def open_trunk_lid(self):
        """กดปุ่ม Open Trunk"""
        self.log("   🔓 เปิดท้ายรถ")
        return self.safe_click(OPEN_TRUNK_CENTER[0], OPEN_TRUNK_CENTER[1], 1.0)
    
    def ensure_garage_menu(self, attempts=4):
        """พยายามเปิดเมนูโรงรถให้ได้"""
        self.log("🔹 พยายามเปิดเมนูโรงรถ")
        for attempt in range(1, attempts + 1):
            self.log(f"   📟 ลองครั้งที่ {attempt}/{attempts}")
            if not self.safe_press('e', delay=0.8, hold_time=0.35):
                return False
            if ImageDetector.wait_for_image(ASSETS['car_menu'], timeout=2, confidence=0.7):
                self.log("✅ เมนูโรงรถเปิดเรียบร้อย")
                return True
            self.focus_game_window()
        return False

    def execute_step(self, index, func, *args, **kwargs):
        """ห่อขั้นตอนหลักเพื่อบอกระบบว่า Step ไหนกำลังทำ"""
        with self.state_lock:
            self.current_step_index = index
            self.last_state = self.STEP_STATE_KEYS.get(index, self.last_state)
        self.step_busy.set()
        try:
            return func(*args, **kwargs)
        finally:
            self.step_busy.clear()

    def perform_hunger_sequence(self, force=False):
        """ทำตามขั้นตอนการกินตามที่ผู้ใช้กำหนด"""
        self.log("🍽️ >>> เริ่มขั้นตอนการกิน (ตามตัวจับเวลา) <<<")
        self.safe_press('esc', 0.3, repeat=2, force=force)
        self.safe_press('t', 0.6, force=force)
        salad_pos = ImageDetector.wait_for_image(ASSETS['inv_salad'], timeout=5)
        if salad_pos:
            self.log(f"  ✅ เจอสลัดที่ {salad_pos} - คลิกขวาแล้วซ้ายเพื่อกิน")
            pyautogui.rightClick(salad_pos[0], salad_pos[1])
            time.sleep(0.2)
            pyautogui.click(salad_pos[0], salad_pos[1])
            time.sleep(0.4)
        else:
            self.log("  ❌ ไม่เจอสลัดในกระเป๋า!")
        self.safe_press('esc', 0.4, force=force)
        self.log("  ⏱️ รอ 10 วินาทีแล้วกด Q เพื่อกลับท่าเดิม")
        time.sleep(EATING_STAND_TIME)
        self.safe_press('q', 0.5, force=force)

    def resume_after_eating(self, step_finished):
        """นำผู้เล่นกลับไปยังต้นทางของขั้นตอนถัดไป"""
        self.focus_game_window()
        time.sleep(0.2)
        if step_finished == 7:
            self.log("🔁 กลับไปเริ่มรอบใหม่ (Step 1)")
            return

        self.log(f"🔄 กลับไปเตรียม Step {step_finished + 1}")
        self.safe_press('g', 0.8, force=True)
        if step_finished >= 2 and step_finished <= 6:
            add_pos = ImageDetector.wait_for_image(ASSETS['add_animals'], timeout=5)
            if add_pos:
                self.safe_click(add_pos[0], add_pos[1], 0.8, force=True)
            else:
                self.log("   ⚠️ หา Add Animals หลังให้อาหารไม่เจอ - รบกวนตรวจสอบ")
        elif step_finished == 1:
            self.log("   📍 พร้อมทำ Step 2 ต่อทันที")

    def check_hunger_and_eat(self, step_finished, force=False, resume=True):
        """ตรวจสอบเวลามื้ออาหารและกินถ้าถึงกำหนด"""
        if not self.running:
            return False
        now = datetime.now()
        meal_due = self.next_meal_time is None or now >= self.next_meal_time
        if not force and not meal_due:
            self.update_next_meal_display()
            self.update_status(hunger=f"🟢 Full ({self.next_meal_text})")
            return False

        if force:
            self.log("🍽️ Forced meal before continuing.")
        else:
            self.log("🍽️ Next meal due - starting hunger routine.")

        self.update_status(hunger="🔴 กำลังกิน")
        self.perform_hunger_sequence(force=True)
        self.last_meal_time = time.time()
        self.next_meal_time = datetime.now() + timedelta(seconds=HUNGER_INTERVAL_SECONDS)
        interval_mins = HUNGER_INTERVAL_SECONDS // 60
        self.log(f"🍽️ Meal finished. Next meal in {interval_mins // 60}h {interval_mins % 60}m.")
        self.update_next_meal_display()
        if resume:
            self.resume_after_eating(step_finished)
        self.update_status(hunger="🟢 Full")
        return True

    def _get_step_handler(self, step_index):
        """คืนฟังก์ชันที่ใช้รันขั้นตอนตามหมายเลข"""
        return {
            1: self.step_1_open_menu,
            2: self.step_2_open_shop,
            3: self.step_3_spawn_ducks,
            4: self.step_4_buy_food,
            5: self.step_5_enable_auto_speed,
            6: self.step_6_wait_and_harvest,
            7: self.step_7_store_in_car,
        }.get(step_index)

    # =========================================================================
    # ขั้นตอนที่ 1: เปิดเมนูเลี้ยงสัตว์
    # =========================================================================
    
    def step_1_open_menu(self):
        """ขั้นตอนที่ 1: กด G เพื่อเปิดเมนูเลี้ยงสัตว์"""
        self.update_status(step="ขั้นตอนที่ 1: เปิดเมนู")
        self.log("🔹 กด G เพื่อเปิดเมนูเลี้ยงสัตว์")
        self.focus_game_window()
        return self.safe_press('g', 1.0)
    
    # =========================================================================
    # ขั้นตอนที่ 2: เปิดร้านค้าและเช็คหน้าเมนู
    # =========================================================================
    
    def step_2_open_shop(self):
        """ขั้นตอนที่ 2: กด Add Animals และเช็คว่าอยู่หน้าไหน"""
        self.update_status(step="ขั้นตอนที่ 2: เปิดร้านค้า")
        self.log("🔹 มองหาปุ่ม Add Animals")
        
        # หาและกดปุ่ม Add Animals
        pos = ImageDetector.wait_for_image(ASSETS['add_animals'], timeout=5)
        if not pos:
            self.log("❌ ไม่เจอปุ่ม Add Animals!")
            return None
        
        self.log(f"✅ เจอปุ่ม Add Animals ที่ {pos}")
        if not self.safe_click(pos[0], pos[1], 1.5):
            return None
        
        # เช็คว่าอยู่หน้าไหน: Pets หรือ Foods
        time.sleep(1)
        pets_menu = ImageDetector.find_image(ASSETS['shop_pets_menu'])
        foods_menu = ImageDetector.find_image(ASSETS['shop_foods_menu'])
        
        if pets_menu:
            self.log("📍 ตอนนี้อยู่หน้า PETS")
            return 'pets'
        elif foods_menu:
            self.log("📍 ตอนนี้อยู่หน้า FOODS")
            return 'foods'
        else:
            self.log("❌ ไม่สามารถระบุหน้าเมนูได้!")
            return None
    
    # =========================================================================
    # ขั้นตอนที่ 3: เรียกเป็ด (Spawn Ducks)
    # =========================================================================
    
    def step_3_spawn_ducks(self):
        """ขั้นตอนที่ 3: เรียกเป็ด 11 ตัว"""
        self.update_status(step="ขั้นตอนที่ 3: เรียกเป็ด")
        self.log("🔹 เตรียมเรียกเป็ด")
        
        # กด Tab Peds
        pos = ImageDetector.wait_for_image(ASSETS['tab_peds'], timeout=5)
        if not pos:
            self.log("❌ ไม่เจอ Tab Peds!")
            return False
        
        self.log("✅ กด Tab Peds")
        if not self.safe_click(pos[0], pos[1], 1.0):
            return False
        
        # หาปุ่ม Spawn
        spawn_pos = ImageDetector.wait_for_image(ASSETS['spawn_btn'], timeout=5)
        if not spawn_pos:
            self.log("❌ ไม่เจอปุ่ม Spawn!")
            return False
        
        # กด Spawn 11 ครั้ง (แต่หยุดถ้าเจอ limit_full)
        self.log("🦆 เริ่มเรียกเป็ด...")
        spawned = 0
        for i in range(11):
            if not self.running:
                return False

            self.log(f"🦆 เรียกเป็ดตัวที่ {i + 1}/11")
            if not self.safe_click(spawn_pos[0], spawn_pos[1], 0.3):
                return False
            spawned += 1
            time.sleep(0.4)
        
        self.log(f"✅ เรียกเป็ดเสร็จแล้ว (เรียกสำเร็จ {spawned} ตัว)")
        return True
    
    # =========================================================================
    # ขั้นตอนที่ 4: ซื้ออาหาร
    # =========================================================================
    
    def step_4_buy_food(self):
        """ขั้นตอนที่ 4: ซื้ออาหาร 20 หน่วย"""
        self.update_status(step="ขั้นตอนที่ 4: ซื้ออาหาร")
        self.log("🔹 เตรียมซื้ออาหาร")
        
        # กด Tab Foods
        pos = ImageDetector.wait_for_image(ASSETS['tab_foods'], timeout=5)
        if not pos:
            self.log("❌ ไม่เจอ Tab Foods!")
            return False
        
        self.log("✅ กด Tab Foods")
        if not self.safe_click(pos[0], pos[1], 1.0):
            return False
        
        # ยืนยันว่าอยู่หน้า Foods
        if not ImageDetector.wait_for_image(ASSETS['food_page'], timeout=5):
            self.log("⚠️ ไม่พบหน้ารายการอาหาร แต่จะพยายามทำต่อ")

        # 4.1 กดตรง 84,539 แล้ว กดลบ 3 ครั้ง แล้วพิมพ์ 20
        input_x, input_y = 84, 539
        self.log(f"✏️ 4.1 คลิกช่องจำนวนที่พิกัด ({input_x},{input_y}) ลบ 3 ครั้งแล้วพิมพ์ 20")
        if not self.safe_click(input_x, input_y, 0.3):
            return False
        if not self.safe_press('backspace', delay=0.15, repeat=3):
            return False
        if not self.safe_write("20", 0.5):
            return False

        # 4.2 กดปุ่ม Purchase เพื่อซื้ออาหาร
        purchase_pos = ImageDetector.wait_for_image(ASSETS['purchase_btn'], timeout=5)
        if not purchase_pos:
            self.log("❌ ไม่เจอปุ่ม Purchase!")
            return False
        
        self.log("💰 กด Purchase")
        if not self.safe_click(purchase_pos[0], purchase_pos[1], 1.0):
            return False
        
        self.log("✅ ซื้ออาหารเสร็จแล้ว")
        return True
    
    # =========================================================================
    # ขั้นตอนที่ 5: เปิด Auto Speed
    # =========================================================================
    
    def step_5_enable_auto_speed(self):
        """ขั้นตอนที่ 5: เปิด Auto Speed (ครั้งแรกเท่านั้น)"""
        self.update_status(step="ขั้นตอนที่ 5: เปิด Auto Speed")
        
        # ถ้าเปิดไว้แล้ว ให้ข้าม
        if self.auto_speed_enabled:
            self.log("✅ Auto Speed เปิดไว้แล้ว - ข้าม")
            return True
        
        self.log("🔹 เช็คสถานะ Auto Speed")
        
        # เช็คว่าเปิดอยู่แล้วหรือยัง
        if ImageDetector.find_image(ASSETS['auto_speed_on']):
            self.log("✅ Auto Speed เปิดอยู่แล้ว")
            self.auto_speed_enabled = True
            return True
        
        # ถ้ายังปิดอยู่ ให้กดเปิด
        off_pos = ImageDetector.find_image(ASSETS['auto_speed_off'])
        if off_pos:
            self.log("🔄 กดเปิด Auto Speed")
            if not self.safe_click(off_pos[0], off_pos[1], 1.0):
                return False
            self.auto_speed_enabled = True
            self.log("✅ เปิด Auto Speed แล้ว")
        else:
            self.log("⚠️ ไม่เจอปุ่ม Auto Speed (อาจเปิดอยู่แล้ว)")
            self.auto_speed_enabled = True
        
        return True
    
    # =========================================================================
    # ขั้นตอนที่ 6: รอเป็ดโตและเก็บเป็ด
    # =========================================================================
    
    def step_6_wait_and_harvest(self):
        """ขั้นตอนที่ 6: รอเป็ดโตและเก็บเป็ด"""
        self.update_status(step="ขั้นตอนที่ 6: รอเป็ดโต")
        self.log("⏰ รอเป็ดโตเป็นเวลา 31.30 นาที")

        now = datetime.now()
        if self.next_meal_time and now + timedelta(seconds=STEP6_WAIT_SECONDS) > self.next_meal_time:
            self.log("🍽️ Next meal would trigger during wait - feeding first.")
            self.check_hunger_and_eat(6, force=True, resume=True)
            self.focus_game_window()

        end_time = datetime.now() + timedelta(seconds=STEP6_WAIT_SECONDS)

        while datetime.now() < end_time:
            if not self.running:
                return False
            remaining = int((end_time - datetime.now()).total_seconds())
            mins, secs = divmod(max(0, remaining), 60)
            self.update_status(time_remaining=f"{mins:02d}:{secs:02d}")
            self.update_next_meal_display()
            self.update_server_reset_display()
            time.sleep(1)

        self.update_status(time_remaining="00:00")
        self.log("✅ Wait complete - harvesting ducks")

        self.update_status(step="ขั้นตอนที่ 6: เก็บเป็ด")
        if ImageDetector.wait_for_image(ASSETS['duck_mature'], timeout=10):
            self.log("🦆 Mature ducks detected")
        else:
            self.log("⚠️ Duck maturity icon not found, proceeding anyway")

        slot_x = 809
        slot_y = 352

        self.log(f"🎯 Harvesting ducks at ({slot_x}, {slot_y})")
        for i in range(10):
            if not self.running:
                return False
            self.log(f"🦆 Harvest tap {i + 1}/10")
            if not self.safe_click(slot_x, slot_y, 1.0):
                return False

        self.log("✅ Harvest complete")
        return True
    
    # =========================================================================
    # ขั้นตอนที่ 7: เก็บเป็ดใส่ท้ายรถ
    # =========================================================================
    
    def step_7_store_in_car(self):
        """ขั้นตอนที่ 7: เก็บเป็ดใส่ท้ายรถ"""
        self.update_status(step="ขั้นตอนที่ 7: เก็บใส่รถ")
        self.focus_game_window()
        
        # 7.1 กด Esc 2 ครั้งเพื่อปิดเมนูเลี้ยงสัตว์
        self.log("🔹 7.1 กด Esc 2 ครั้งเพื่อปิดเมนูเลี้ยงสัตว์")
        if not self.safe_press('esc', 0.4, repeat=2):
            return False
        
        # 7.2 กด E เพื่อเปิดเมนูโรงรถ (พร้อม fallback รีเฟรช UI)
        self.log("🔹 7.2 กด E เพื่อเปิดเมนูโรงรถ")
        garage_open = self.ensure_garage_menu()
        if not garage_open:
            self.log("⚠️ เปิดไม่ได้ทันที - ทำขั้นตอนที่ 2 เพิ่มอีก 3 รอบตามคำสั่ง")
            for retry in range(1, 4):
                self.log(f"   🔁 รีเฟรชรอบ {retry}/3")
                self.refresh_shop_ui_for_garage(rounds=1)
                garage_open = self.ensure_garage_menu()
                if garage_open:
                    break
        
        if not garage_open:
            self.log("❌ ไม่สามารถเปิดเมนูโรงรถได้หลังรีเฟรช 3 รอบ")
            self.quit_game()
            return False
        
        target_label = None
        target_center = None

        car1_available = self.car1_current_round < self.car1_max_rounds
        car2_available = self.car2_current_round < self.car2_max_rounds
        car3_available = self.car3_current_round < self.car3_max_rounds

        if car1_available:
            target_label = "รถคันที่ 1"
            target_center = CAR1_CENTER
        elif car2_available:
            target_label = "รถคันที่ 2"
            target_center = CAR2_CENTER
        elif car3_available:
            target_label = "รถคันที่ 3"
            target_center = CAR3_CENTER
        else:
            self.log(
                "All 3 Cars Full! Stopping Bot. "
                f"(Car 1: {self.car1_current_round}/{self.car1_max_rounds}, "
                f"Car 2: {self.car2_current_round}/{self.car2_max_rounds}, "
                f"Car 3: {self.car3_current_round}/{self.car3_max_rounds})"
            )
            self.update_garage_status()
            self.quit_game()
            self.running = False
            return False

        self.log(f"🔹 7.3 เลือก {target_label}")
        if not self.safe_click(target_center[0], target_center[1], 0.8):
            self.log(f"❌ เลือก {target_label} ไม่สำเร็จ")
            return False

        self.log("🔹 7.4 เปิดท้ายรถ")
        if not self.open_trunk_lid():
            self.log("❌ เปิดท้ายรถไม่สำเร็จ")
            return False

        # 7.5 ลากเป็ดจากช่อง Inventory ไปท้ายรถ
        self.log("🔹 7.5 ลากเป็ดจากช่อง Inventory ไปไว้ท้ายรถ")
        if not self.transfer_ducks_to_trunk():
            self.log("❌ ไม่สามารถย้ายเป็ดได้ - ยกเลิกขั้นตอนที่ 7")
            return False

        if target_label == "รถคันที่ 1":
            self.car1_current_round = min(
                self.car1_current_round + 1, self.car1_max_rounds
            )
            self.log(
                f"✅ Stored in Car 1. Count: {self.car1_current_round}/{self.car1_max_rounds}"
            )
        elif target_label == "รถคันที่ 2":
            self.car2_current_round = min(
                self.car2_current_round + 1, self.car2_max_rounds
            )
            self.log(
                f"✅ Stored in Car 2. Count: {self.car2_current_round}/{self.car2_max_rounds}"
            )
        else:
            self.car3_current_round = min(
                self.car3_current_round + 1, self.car3_max_rounds
            )
            self.log(
                f"✅ Stored in Car 3. Count: {self.car3_current_round}/{self.car3_max_rounds}"
            )
        self.update_garage_status()

        # 7.7 กด Esc ออกจากหน้าโรงรถ
        self.log("🔹 7.7 กด Esc ออกจากหน้าโรงรถ")
        if not self.safe_press('esc', 0.8):
            return False

        # 7.8 กด Q เพื่อพิงกำแพง
        self.log("🔹 7.8 กด Q เพื่อพิงกำแพง")
        if not self.safe_press('q', 0.8):
            return False

        # 7.9 วนกลับไปเริ่มขั้นตอนที่ 1
        self.log("🔹 7.9 เสร็จสิ้นขั้นตอนที่ 7 - วนกลับไปเริ่มขั้นตอนที่ 1")
        self.log("✅ เก็บเป็ดใส่รถเสร็จแล้ว")
        return True
    
    # =========================================================================
    # ลูปหลัก (MAIN LOOP)
    # =========================================================================
    
    def run_main_loop(self):
        """ลูปหลักของบอท"""
        self.log("=" * 60)
        self.log("🦆 เริ่มทำงาน Duck Farm Bot 🦆")
        self.log("=" * 60)
        self.running = True
        
        try:
            while self.running:
                if not self.check_server_safety():
                    break
                if not self.execute_step(1, self.step_1_open_menu):
                    break
                self.check_hunger_and_eat(1)
                
                shop_state = self.execute_step(2, self.step_2_open_shop)
                if not shop_state:
                    break
                self.check_hunger_and_eat(2)
                
                if shop_state == 'pets':
                    if not self.execute_step(3, self.step_3_spawn_ducks):
                        break
                    self.check_hunger_and_eat(3)
                    if not self.execute_step(4, self.step_4_buy_food):
                        break
                    self.check_hunger_and_eat(4)
                elif shop_state == 'foods':
                    if not self.execute_step(4, self.step_4_buy_food):
                        break
                    self.check_hunger_and_eat(4)
                    if not self.execute_step(3, self.step_3_spawn_ducks):
                        break
                    self.check_hunger_and_eat(3)
                
                if not self.execute_step(5, self.step_5_enable_auto_speed):
                    break
                self.check_hunger_and_eat(5)
                
                if not self.execute_step(6, self.step_6_wait_and_harvest):
                    break
                self.check_hunger_and_eat(6)
                
                if not self.execute_step(7, self.step_7_store_in_car):
                    break
                self.check_hunger_and_eat(7)

                if self.stop_after_round_flag:
                    self.log("🟡 Soft stop flag detected. Ending after current round.")
                    self.stop_after_round_flag = False
                    break
                
                # วนกลับไปทำใหม่
                self.log("=" * 60)
                self.log("🔄 รอบนี้เสร็จแล้ว - เริ่มรอบใหม่")
                self.log("=" * 60)
                time.sleep(2)
        
        except Exception as e:
            self.log(f"❌ เกิดข้อผิดพลาด: {str(e)}")
            import traceback
            self.log(traceback.format_exc())
        
        finally:
            self.running = False
            self.update_status(step="หยุดทำงาน")
            self.log("=" * 60)
            self.log("🛑 บอทหยุดทำงานแล้ว")
            self.log("=" * 60)
            if self.gui_callback:
                self.gui_callback('bot_state', 'stopped')
    
    # =========================================================================
    # ปุ่มควบคุม (CONTROL METHODS)
    # =========================================================================
    
    def test_step(self, step_index):
        """ทดสอบขั้นตอนตามหมายเลข (1-7) ตามคำสั่งผู้ใช้"""
        if self.running:
            self.log("⚠️ ไม่สามารถทดสอบระหว่างที่บอทกำลังทำงาน")
            return False
        handler = self._get_step_handler(step_index)
        if handler is None:
            self.log(f"⚠️ ไม่มีขั้นตอนที่ {step_index} ให้ทดสอบ")
            return False
        title = self.STEP_TITLES.get(step_index, f"ขั้นตอนที่ {step_index}")
        self.log(f"🧪 === ทดสอบ{title} ===")
        self.running = True
        with self.state_lock:
            self.current_step_index = step_index
            self.last_state = self.STEP_STATE_KEYS.get(step_index, self.last_state)
        try:
            result = handler()
            if result:
                extra = f" (ผลลัพธ์: {result})" if isinstance(result, str) else ""
                self.log(f"✅ ทดสอบ{title} สำเร็จ{extra}")
            else:
                self.log(f"❌ ทดสอบ{title} ล้มเหลวหรือถูกยกเลิก")
            return bool(result)
        except Exception as exc:
            self.log(f"❌ เกิดข้อผิดพลาดระหว่างทดสอบ{title}: {exc}")
            import traceback
            self.log(traceback.format_exc())
            return False
        finally:
            self.running = False
            self.update_status(step="ทดสอบเสร็จสิ้น")

    def test_hunger_from_step(self, step_index):
        """ทดสอบลูปให้อาหารโดยอ้างอิงสถานะจากขั้นตอนที่เลือก"""
        if self.running:
            self.log("⚠️ ไม่สามารถทดสอบระบบอาหารระหว่างที่บอทกำลังทำงาน")
            return False
        if step_index not in self.STEP_TITLES:
            self.log(f"⚠️ ไม่มีขั้นตอนหมายเลข {step_index} สำหรับทดสอบระบบอาหาร")
            return False

        prev_step = self.current_step_index
        prev_state = self.last_state
        self.log(f"🧪 === ทดสอบระบบอาหารจาก{self.STEP_TITLES[step_index]} ===")
        with self.state_lock:
            self.current_step_index = step_index
            self.last_state = self.STEP_STATE_KEYS.get(step_index, self.last_state)

        self.running = True
        try:
            self.check_hunger_and_eat(step_index, force=True)
            self.log("✅ ทดสอบระบบอาหารเสร็จสิ้น")
            return True
        finally:
            self.paused = False
            with self.state_lock:
                self.current_step_index = prev_step
                self.last_state = prev_state
                self.hunger_interrupt_active = False
            self.running = False
            self.update_status(step="ทดสอบระบบอาหารเสร็จสิ้น")
            self.update_status(hunger="🟢 Full")

    def start(
        self,
        initial_delay_minutes=0,
        car1_start=0,
        car2_start=0,
        car1_max_limit=None,
        car2_max_limit=None,
        car3_start=0,
        car3_max_limit=None,
        run_in_thread=True,
    ):
        """เริ่มบอท พร้อมตั้งเวลามื้อแรก"""
        if self.running:
            return

        try:
            delay_minutes = max(0, int(initial_delay_minutes))
        except (TypeError, ValueError):
            delay_minutes = 0

        try:
            car1_limit = max(0, int(car1_max_limit))
        except (TypeError, ValueError):
            car1_limit = CAR1_CAPACITY
        try:
            car2_limit = max(0, int(car2_max_limit))
        except (TypeError, ValueError):
            car2_limit = CAR2_CAPACITY
        try:
            car3_limit = max(0, int(car3_max_limit))
        except (TypeError, ValueError):
            car3_limit = CAR3_CAPACITY

        self.car1_max_rounds = car1_limit
        self.car2_max_rounds = car2_limit
        self.car3_max_rounds = car3_limit

        try:
            car1_value = max(0, int(car1_start))
        except (TypeError, ValueError):
            car1_value = 0
        try:
            car2_value = max(0, int(car2_start))
        except (TypeError, ValueError):
            car2_value = 0
        try:
            car3_value = max(0, int(car3_start))
        except (TypeError, ValueError):
            car3_value = 0

        self.car1_current_round = (
            min(car1_value, self.car1_max_rounds)
            if self.car1_max_rounds > 0
            else 0
        )
        self.car2_current_round = (
            min(car2_value, self.car2_max_rounds)
            if self.car2_max_rounds > 0
            else 0
        )
        self.car3_current_round = (
            min(car3_value, self.car3_max_rounds)
            if self.car3_max_rounds > 0
            else 0
        )
        self.update_garage_status()
        self.server_reset_warning_issued = False
        self.stop_after_round_flag = False

        self.next_meal_time = datetime.now() + timedelta(minutes=delay_minutes)
        if delay_minutes == 0:
            self.log("🕒 System started. First meal scheduled immediately.")
        else:
            self.log(f"🕒 System started. First meal scheduled in {delay_minutes} minutes.")

        self.update_next_meal_display()
        self.update_status(hunger="🟢 Full", time_remaining="--:--")
        self.update_server_reset_display()

        if self.gui_callback:
            self.gui_callback('bot_state', 'running')

        if run_in_thread:
            self._worker_thread = threading.Thread(target=self.run_main_loop, daemon=True)
            self._worker_thread.start()
        else:
            self._worker_thread = None
            self.run_main_loop()

    def stop(self):
        """หยุดบอท"""
        self.log("⏸️ กำลังหยุดบอท...")
        self.running = False
        self.paused = False
        self.stop_after_round_flag = False
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=1.5)
        self._worker_thread = None
    
    def finish_round_and_stop(self):
        """Try to queue a soft stop; returns True if the request is newly scheduled."""
        if not self.running:
            self.log("ℹ️ Soft stop ignored because the bot is not running.")
            return False
        if self.stop_after_round_flag:
            self.log("ℹ️ Soft stop already scheduled.")
            return False
        self.stop_after_round_flag = True
        self.log("Command Received: Bot will stop after Step 7.")
        return True
    
    def test_step_7(self):
        """ทดสอบเฉพาะขั้นตอนที่ 7"""
        self.test_step(7)


def main():
    """Entry point placeholder for legacy imports."""
    print("DuckFarmBot logic module loaded. Run the PyQt UI script to start the bot.")


if __name__ == "__main__":
    main()
