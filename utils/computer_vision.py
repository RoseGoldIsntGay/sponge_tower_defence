import cv2
import numpy as np
import pytesseract
from numpy import ndarray
from PIL import ImageGrab
from PIL.Image import Image


def preprocess_image(image: Image | ndarray) -> ndarray:
    if isinstance(image, Image):
        image = np.array(image)

    lower_bound = np.array([30, 30, 30])
    upper_bound = np.array([150, 255, 255])
    mask = cv2.bitwise_not(
        cv2.inRange(cv2.cvtColor(image, cv2.COLOR_BGR2HSV), lower_bound, upper_bound)
    )
    result = cv2.bitwise_and(image, image, mask=mask)
    gray = cv2.cvtColor(result, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return thresh


def screenshot(region: tuple[int, int, int, int] | None = None) -> Image:
    """
    TODO
    """
    # TODO - Use the winapi to get a screenshot, and compare performance with ImageGrab.grab()
    # https://stackoverflow.com/a/3586280/1893164
    im = ImageGrab.grab()
    if region is not None:
        assert len(region) == 4, "region argument must be a tuple of four ints"
        assert (
            isinstance(region[0], int)
            and isinstance(region[1], int)
            and isinstance(region[2], int)
            and isinstance(region[3], int)
        ), "region argument must be a tuple of four ints"
        im = im.crop((region[0], region[1], region[2], region[3]))

    return im


def screenshot_get_text(region: tuple[int, int, int, int]) -> str:
    return pytesseract.image_to_string(preprocess_image(screenshot(region))).strip()
