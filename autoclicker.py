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

KEYBOARD_CONTROLLER = keyboard.Controller()

AUTOCLICKER_KEYBIND = Key.f1


class AutoClicker:
    toggled = False


def on_press(key: Key | KeyCode | None, auto_clicker: AutoClicker) -> None:
    if key == KeyCode.from_char("\x03"):
        raise KeyboardInterrupt

    if key == AUTOCLICKER_KEYBIND:
        auto_clicker.toggled = not auto_clicker.toggled


def main():
    auto_clicker = AutoClicker()

    keyboard_listener = keyboard.Listener(
        on_press=lambda key: on_press(key, auto_clicker),
    )
    keyboard_listener.start()

    while True:
        if auto_clicker.toggled:
            pydirectinput.click()


if __name__ == "__main__":
    main()
