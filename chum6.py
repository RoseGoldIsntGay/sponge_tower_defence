import os
import re
import threading
import time
from datetime import datetime
from enum import Enum
from io import BytesIO
from pathlib import Path
from typing import Tuple

import pydirectinput
import pytesseract
import screeninfo
from dotenv import load_dotenv
from pynput import keyboard
from pynput.keyboard import Key, KeyCode
from win32gui import FindWindow, GetForegroundWindow

from utils.computer_vision import screenshot, screenshot_get_text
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

UPGRADE_REGEX = re.compile(r"Upgrade \[(\d+)\]")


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
    upgrade_pointer = 0
    saved_level_screenshot = False

    previous_timestamp = time.time()
    start_timestamp = time.time()
    last_report_timestamp = time.time() - 560
    last_diconnect_check_timestamp = 0.0
    win_timestamps = []
    rank_screenshot: BytesIO | None = None
    rewards = Rewards()
    settings = Settings(webhook_url=env("WEBHOOK_URL"))

    def reset_variables(self):
        self.state = MacroState.IDLE
        self.upgrade_pointer = 0
        self.saved_level_screenshot = False

    def reconnect(self):
        self.reset_variables()

        logger.info("Reconnecting...")

        for step_name, step in ReconnectSteps.steps:
            logger.info(step_name)
            step()

        time.sleep(10)


class MacroSteps:
    start_wave_position = (950, 780)
    units = [
        (KeyCode.from_char("3"), (423, 587), 0),
        (KeyCode.from_char("3"), (20, 706), 0),
        (KeyCode.from_char("1"), (1592, 936), 5),
        (KeyCode.from_char("5"), (943, 679), 4),
        (KeyCode.from_char("6"), (677, 738), 2),
        (KeyCode.from_char("2"), (811, 583), 2),
        # (KeyCode.from_char("4"), (20, 860), 3),
        # (KeyCode.from_char("4"), (540, 750), 5),
        # (KeyCode.from_char("4"), (390, 613), 3),
    ]
    unit_screen_location = (1835, 434)
    unit_upgrade_locations = [
        (1348, 437, 1490, 460),
        (1543, 437, 1700, 460),
        (1743, 437, 1900, 460),
        (1348, 747, 1490, 771),
        (1543, 747, 1700, 771),
        (1743, 747, 1900, 771),
    ]
    rewards_location = (624, 805)
    xp_bar_location = (783, 910, 1136, 942)

    disconnect_location = (890, 428, 1026, 450)


class ReconnectSteps:
    steps = [
        (
            "Clicking the reconnect button",
            lambda: click_position(ReconnectSteps.reconnect_button_location),
        ),
        ("Waiting 10 seconds", lambda: time.sleep(20)),
        (
            "Clicking the play button",
            lambda: click_position(ReconnectSteps.play_button_location),
        ),
        ("Walking to play are", lambda: send_key(KeyCode.from_char("w"), delay=5)),
        (
            "Clicking Chum Bucket stage",
            lambda: click_position(ReconnectSteps.chum_bucket_location),
        ),
        ("Selecting stage 6", lambda: click_position(ReconnectSteps.stage_6_location)),
        (
            "Selecting nightmare difficulty",
            lambda: click_position(ReconnectSteps.nightmare_location),
        ),
        (
            "Clicking the ready button",
            lambda: click_position(ReconnectSteps.ready_button_location),
        ),
        (
            "Clicking the start button",
            lambda: click_position(ReconnectSteps.start_button_location),
        ),
        ("Waiting 10 seconds", lambda: time.sleep(10)),
        (
            "Setting game speed to x5",
            lambda: click_position(ReconnectSteps.speed_up_button_location),
        ),
        (
            "Starting the wave",
            lambda: click_position(MacroSteps.start_wave_position),
        ),
    ]
    reconnect_button_location = (1050, 630)
    play_button_location = (215, 440)
    chum_bucket_location = (375, 720)
    stage_6_location = (700, 590)
    nightmare_location = (1371, 530)
    ready_button_location = (1090, 830)
    start_button_location = (1500, 700)
    speed_up_button_location = (1100, 50)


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
    move_mouse(*position)

    for _ in range(click_amount):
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
            if time.time() - macro.last_diconnect_check_timestamp > 10:
                disconnect_message = screenshot_get_text(
                    region=MacroSteps.disconnect_location
                )

                logger.debug(f"Checking for disconnect, {disconnect_message=}")

                if disconnect_message == "Disconnected":
                    macro.reconnect()

                macro.last_diconnect_check_timestamp = time.time()

            match macro.state:
                case MacroState.IDLE:
                    text = screenshot_get_text(region=UIElements.replay["area"])

                    print(text)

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

                    send_key(KeyCode.from_char("q"))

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

                        text = screenshot_get_text(region=location)

                        if text != "Upgrade [MAX]":
                            upgrade_match = UPGRADE_REGEX.match(text)

                            if upgrade_match:
                                upgrade_amount = int(upgrade_match.group(1))

                                click_position(
                                    position=(location[0] + 40, location[1] + 100),
                                    sleep=0.5,
                                    click_amount=5 - upgrade_amount,
                                )
                            else:
                                click_position(
                                    position=(location[0] + 40, location[1] + 100),
                                    sleep=0,
                                )
                            break
                        else:
                            macro.upgrade_pointer += 1

                    if (
                        not macro.saved_level_screenshot
                        and macro.upgrade_pointer
                        == len(MacroSteps.unit_upgrade_locations)
                    ):
                        level_screenshot = screenshot(region=MacroSteps.xp_bar_location)

                        screenshot_buffer = BytesIO()

                        level_screenshot.save(screenshot_buffer, format="PNG")
                        screenshot_buffer.seek(0)

                        macro.rank_screenshot = screenshot_buffer

                        macro.saved_level_screenshot = True

                    text = screenshot_get_text(region=UIElements.replay["area"])

                    if "Replay" in text:
                        macro.state = MacroState.SCREENSHOTTING_REWARDS
                        logger.debug(f"{macro.state=}")
                case MacroState.SCREENSHOTTING_REWARDS:
                    macro.win_timestamps.append(time.time())

                    macro.rewards.add(
                        Rewards(
                            gems=85,
                            coins=90,
                            buckets_of_chum=5,
                            season_xp=250,
                            xp=1025,
                        )
                    )

                    if time.time() - macro.last_report_timestamp > 600:
                        now = datetime.now()

                        threading.Thread(
                            target=lambda: send_rewards_log(
                                macro.settings.webhook_url,
                                timestamp=now,
                                macro=MacroModel(
                                    start_timestamp=macro.start_timestamp,
                                    win_timestamps=macro.win_timestamps,
                                    rewards=macro.rewards,
                                    rank_screenshot=macro.rank_screenshot,
                                ),
                            )
                        ).start()

                        macro.last_report_timestamp = time.time()

                    macro.state = MacroState.REPLAY
                    logger.debug(f"{macro.state=}")


if __name__ == "__main__":
    main()
