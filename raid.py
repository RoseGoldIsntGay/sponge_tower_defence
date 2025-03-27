import os
import re
import threading
import time
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Tuple

import pydirectinput
import pytesseract
import screeninfo
from dotenv import load_dotenv
from pynput import keyboard
from pynput.keyboard import Key, KeyCode
from win32gui import FindWindow, GetForegroundWindow

from utils.computer_vision import preprocess_image, screenshot
from utils.imagesearch import imagesearcharea
from utils.log import setup_logger
from utils.models import MacroModel, Rewards
from utils.settings import Settings, env
from utils.webhook import send_rewards_log

load_dotenv()

logger = setup_logger(__name__)

TALL_MONITOR = False

for m in screeninfo.get_monitors():
    if m.height == 1200:
        TALL_MONITOR = True
        break

pytesseract.pytesseract.tesseract_cmd = (
    "C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
)

KEYBOARD_CONTROLLER = keyboard.Controller()

MACRO_KEYBIND = Key.f1


def get_asset(asset_name: str) -> str:
    return os.path.join(
        Path(__file__).parent,
        "assets",
        asset_name,
    )


class MacroState(Enum):
    IDLE = 0
    REPLAY = 1
    PLACING_UNITS = 2
    OPENING_UNITS_MENU = 3
    UPGRADING_UNITS = 4
    SCREENSHOTTING_REWARDS = 5


class Macro:
    toggled = False
    layouts = [0]
    state: MacroState = MacroState.IDLE
    previous_timestamp = time.time()
    start_timestamp = time.time()
    last_report_timestamp = time.time() - 560
    upgrade_pointer = 0
    win_timestamps = []
    rewards = Rewards()
    settings = Settings(webhook_url=env("WEBHOOK_URL"))

    def reset_variables(self):
        self.state = MacroState.IDLE
        self.upgrade_pointer = 0


class MacroSteps:
    start_wave_position = (950, 780)
    units = [
        (KeyCode.from_char("3"), (122, 760), 0),
        (KeyCode.from_char("3"), (1821, 791), 0),
        (KeyCode.from_char("1"), (677, 780), 5),
        (KeyCode.from_char("5"), (1078, 830), 2),
        # (KeyCode.from_char("6"), (677, 738), 2),
        # (KeyCode.from_char("4"), (540, 750), 5),
        # (KeyCode.from_char("4"), (390, 613), 3),
    ]
    unit_screen_location = (1835, 434)
    # unit_upgrade_location = (1600, 530)
    unit_upgrade_locations = [
        (1543, 437, 1700, 460),
        (1348, 437, 1490, 460),
        (1743, 437, 1900, 460),
        # (1665, 746, 1785, 768),
    ]
    unit_upgrade_location = (1390, 530)
    rewards_location = (624, 805)

    disconnect_location = (890, 428, 1026, 450)


class UIElements:
    replay = {
        "image": get_asset("replay.png"),
        "area": (1330, 830, 1570, 880),
    }
    cash = {
        "area": (800, 840, 910, 900),
    }
    units = {
        "image": get_asset("units.png"),
        "area": (1800, 408, 1876, 475),
    }


def move_mouse(x: int, y: int) -> None:
    pydirectinput.moveTo(x=x, y=y)
    time.sleep(0)
    pydirectinput.moveTo(x=x + 1, y=y + 1)


def click_position(
    position: Tuple[int, int], click_amount: int = 1, sleep: float = 0.2
) -> None:
    for _ in range(click_amount):
        move_mouse(*position)
        pydirectinput.click()
        time.sleep(sleep)


def send_key(*keys: Key | KeyCode, delay=0.1):
    for key in keys:
        KEYBOARD_CONTROLLER.press(key)
    time.sleep(delay)
    for key in keys:
        KEYBOARD_CONTROLLER.release(key)
    time.sleep(0.1)


def on_press(key: Key | KeyCode | None, macro: Macro) -> None:
    if key == KeyCode.from_char("\x03"):
        raise KeyboardInterrupt

    if key == MACRO_KEYBIND:
        macro.toggled = not macro.toggled
        logger.info(f"Macro toggled: {macro.toggled}")

        macro.start_timestamp = time.time()

        if not macro.toggled:
            logger.info(f"{macro.rewards=}")


def main() -> None:
    macro = Macro()

    keyboard_listener = keyboard.Listener(
        on_press=lambda key: on_press(key, macro),
    )

    keyboard_listener.start()

    roblox_hwnd = FindWindow(None, "Roblox")

    while True:
        if macro.toggled and GetForegroundWindow() == roblox_hwnd:
            match macro.state:
                case MacroState.IDLE:
                    text = pytesseract.image_to_string(
                        preprocess_image(screenshot(region=UIElements.replay["area"]))
                    ).strip()

                    if "Replay" in text:
                        macro.state = MacroState.REPLAY
                        logger.debug(f"{macro.state=}")
                case MacroState.REPLAY:
                    macro.reset_variables()

                    click_position(
                        position=(
                            UIElements.replay["area"][0] + 10,
                            UIElements.replay["area"][1] + 10,
                        )
                    )
                    time.sleep(0.5)
                    click_position(MacroSteps.start_wave_position)

                    click_position(MacroSteps.start_wave_position)

                    macro.state = MacroState.PLACING_UNITS
                    logger.debug(f"{macro.state=}")
                case MacroState.PLACING_UNITS:
                    for keybind, position, wait_time in MacroSteps.units:
                        time.sleep(wait_time)
                        send_key(keybind)
                        click_position(position)

                    macro.state = MacroState.OPENING_UNITS_MENU
                    macro.previous_timestamp = time.time()
                    logger.debug(f"{macro.state=}")
                case MacroState.OPENING_UNITS_MENU:
                    units = imagesearcharea(
                        **UIElements.units,
                    )

                    if units or time.time() - macro.previous_timestamp > 10:
                        click_position(MacroSteps.unit_screen_location)

                        macro.state = MacroState.UPGRADING_UNITS
                        logger.debug(f"{macro.state=}")
                case MacroState.UPGRADING_UNITS:

                    for i, location in enumerate(MacroSteps.unit_upgrade_locations):
                        if i < macro.upgrade_pointer:
                            continue

                        text = pytesseract.image_to_string(
                            preprocess_image(screenshot(region=location))
                        ).strip()

                        if text != "Upgrade [MAX]":
                            click_position(
                                position=(location[0] + 40, location[1] + 100), sleep=0
                            )
                            break
                        else:
                            macro.upgrade_pointer += 1

                    text = pytesseract.image_to_string(
                        preprocess_image(screenshot(region=UIElements.replay["area"]))
                    ).strip()

                    if "Replay" in text:
                        macro.state = MacroState.SCREENSHOTTING_REWARDS
                        logger.debug(f"{macro.state=}")
                case MacroState.SCREENSHOTTING_REWARDS:
                    macro.state = MacroState.REPLAY
                    logger.debug(f"{macro.state=}")


if __name__ == "__main__":
    main()
