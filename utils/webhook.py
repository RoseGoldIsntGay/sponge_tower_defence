from datetime import datetime, timedelta
from io import BytesIO

import numpy as np
import requests

from utils.models import MacroModel


def send_rewards_log(url: str, timestamp: datetime, macro: MacroModel) -> None:
    uptime: timedelta = timestamp.replace(microsecond=0) - datetime.fromtimestamp(
        macro.start_timestamp
    ).replace(microsecond=0)
    average_time_per_win = np.mean(np.diff(macro.win_timestamps))

    summary = "%s\n\nHourly:\n%s\n\nUptime: %s\nAverage Time Per Win: %.2fs" % (
        macro.rewards,
        macro.rewards.calculate_hourly_rate(uptime.total_seconds()),
        uptime,
        average_time_per_win,
    )
    requests.post(
        url=url,
        data={
            "content": f"Rewards from <t:{int(timestamp.timestamp())}>:\n```{summary}```",
            "username": "Rewards Bot",
        },
        files=(
            {"file": ("screenshot.png", macro.rank_screenshot, "image/png")}
            if macro.rank_screenshot
            else None
        ),
    )
