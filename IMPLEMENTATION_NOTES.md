# Project Animal Bot - New Server Mode Implementation

## Summary
Successfully added a **3rd Mode/Tab** for "🍓 Strawberry (New Server)" with advanced automation features.

---

## Files Created & Modified

### 1. **new_server_bot.py** (NEW)
Complete backend module for New Server automation with:

#### Features Implemented:
- **Auto-Eat (Hunger System)**
  - Timer-based trigger from user-configurable current hunger & threshold
  - Sequence: Find `Sc_Food.png` → Right Click → Wait 0.5s → Find `Sc_Confirm.png` → Left Click
  - Auto-reset timer after eating
  
- **Auto-Trash Strawberry (Loop)**
  - Interval: Every 3 minutes (180 seconds)
  - Sequence:
    1. Find `Sc_Strawberry.png` → Right Click
    2. Wait 0.5s
    3. Find `Sc_Delete.png` → Left Click
    4. Wait 0.2s
    5. Find `Sc_Max.png` → Left Click
    6. Wait 0.2s
    7. Find `Sc_Confirm.png` → Left Click
  - Error handling: Logs missing images and continues

#### Key Characteristics:
- **Inventory Assumption**: Never opens (no 'T' press) or closes (no 'Esc') inventory
- **Callback Pattern**: Uses callback system for UI communication (log, status, next_eat, next_trash)
- **Threading-Safe**: Compatible with PyQt6 QThread worker pattern
- **Image Matching**: Uses pyautogui with 0.75 confidence threshold

---

### 2. **project_animal_bot_ui.py** (UPDATED)

#### New Imports:
```python
from new_server_bot import NewServerBot
```

#### New Classes:
- **NewServerWorker(QtCore.QThread)**
  - Handles threading for NewServerBot
  - Signals: `log`, `status`, `next_eat`, `next_trash`, `finished`
  - Callback handlers for real-time UI updates

#### New UI Tab: "🍓 Strawberry (New Server)"
**Configuration Card:**
- Current Hunger (%) - SpinBox [0-100, default: 100]
- Eat at Threshold (%) - SpinBox [0-99, default: 10]
- Enable Auto-Trash Strawberry - CheckBox [Default: Checked]

**Status Cards (Real-time):**
- 🍽️ Next Meal in: MM:SS format
- 🗑️ Next Trash in: MM:SS format
- ⚙️ Status: 🟢 ACTIVE / 🟡 TRASH IN PROGRESS / 🔴 HUNGRY - EATING

**Debug Tools:**
- Test Eat button - Simulates eating sequence
- Test Trash Cycle button - Simulates trash strawberry sequence

#### Theme: Pastel Sage Green
- Background: #F7F9F8 → Dark variant #0a0f0d
- Accent: #A8D5BA (Sage Green) → #7dd4b0 highlights
- Text: #2D3436 → #d7efe6 (light variant)
- Status cards styled with subtle borders & smooth animations

#### Updated Methods:
- `start_bot()` - Added tab index check for 3rd tab
- `stop_bot()` - Added new_server mode stopping
- `_start_new_server_bot()` - Launches NewServerWorker with parameters
- `_update_new_server_status()` - Updates status card with colors
- `_update_new_server_next_eat()` - Updates next meal timer
- `_update_new_server_next_trash()` - Updates next trash timer
- `_on_new_server_finished()` - Cleanup after bot stops
- `_test_new_server_eat()` - Tests eat sequence with 2s delay
- `_test_new_server_trash()` - Tests trash sequence with 2s delay

---

## Image Asset Requirements

Place these files in `PhotoUse/` folder:
```
PhotoUse/
├── Sc_Food.png        (Used in auto-eat feature)
├── Sc_Confirm.png     (Used in both eat & trash sequences)
├── Sc_Strawberry.png  (Used to find strawberry)
├── Sc_Delete.png      (Used in trash deletion)
└── Sc_Max.png         (Used to set max quantity in trash)
```

---

## How It Works

### Auto-Eat Flow:
1. User sets current hunger % and eat threshold %
2. Bot calculates time until eating: `(current_hunger - threshold) * 1.05 minutes`
3. Timer counts down, displays "Next Meal in MM:SS"
4. When timer reaches zero:
   - Finds food image on screen
   - Right-clicks to open context menu
   - Waits 0.5 seconds
   - Finds and left-clicks confirm button
   - Resets timer for next meal cycle

### Auto-Trash Flow:
1. User enables "Auto-Trash Strawberry" checkbox
2. Bot runs trash cycle every 3 minutes
3. Multi-step image matching sequence:
   - Right-click strawberry item
   - Click delete option
   - Click max quantity button
   - Click confirm to delete all
4. On success, reschedules next trash for 3 minutes later
5. On image not found, logs step failure and retries in 30 seconds

### Status Updates:
- Real-time countdown timers
- Active/Idle status indicators with color coding:
  - 🟢 ACTIVE (green) - Normal operation
  - 🟡 TRASH IN PROGRESS (yellow) - Deleting strawberries
  - 🔴 HUNGRY (red) - Eating sequence in progress

---

## Error Handling

- **Missing Images**: Logs "Image [Name] not found, skipping step" and attempts retry
- **Detection Failures**: Uses 0.75 confidence threshold to minimize false positives
- **Thread Safety**: All UI updates via Qt signals (thread-safe)
- **Graceful Shutdown**: `stop_event` mechanism for clean termination

---

## Testing

Use the debug buttons in the UI:
1. **Test Eat** - Simulates finding food and eating (2s delay)
2. **Test Trash Cycle** - Simulates full trash strawberry sequence (2s delay)

Logs show detailed step-by-step feedback with emojis for clarity.

---

## Integration with Existing Bots

- Shares same UI architecture as Duck Farm and Fishing modes
- Compatible with existing `StatusCard` component
- Uses same `IMAGE_PATH` from `duck_farm_bot_v2.py`
- Follows established callback pattern from `FishingBot`
- No conflicts with existing code

---

## Notes

✅ Constraints Satisfied:
- Inventory is ALWAYS OPEN (never opens/closes)
- Automatic garbage collection with deleteLater()
- Proper thread lifecycle management
- Full error logging for debugging
- Beautiful pastel sage green theme consistency
