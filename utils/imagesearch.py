import time
from typing import Tuple

from python_imagesearch import imagesearch

NULL_POSITION = [-1, -1]


def imagesearcharea(
    image: str, area: Tuple[int, int, int, int], precision=0.8
) -> Tuple[int, int] | None:
    pos = imagesearch.imagesearcharea(
        image=image, x1=area[0], y1=area[1], x2=area[2], y2=area[3], precision=precision
    )
    return (pos[0] + area[0], pos[1] + area[1]) if pos != NULL_POSITION else None


def imagesearch_region_numLoop(
    image: str,
    timesample: float,
    max_samples: int,
    area: Tuple[int, int, int, int],
    precision=0.8,
) -> Tuple[int, int] | None:
    pos = imagesearcharea(image=image, area=area, precision=precision)
    count = 0

    while pos is None:
        pos = imagesearcharea(image=image, area=area, precision=precision)

        count = count + 1
        if count > max_samples:
            break

        time.sleep(timesample)

    return pos
