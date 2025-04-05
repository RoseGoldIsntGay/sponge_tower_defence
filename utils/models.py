from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import List


@dataclass
class Rewards:
    challenge_tokens: float = 0
    gems: float = 0
    coins: float = 0
    buckets_of_chum: float = 0
    season_xp: float = 0
    xp: float = 0

    def add(self, reward: Rewards) -> None:
        self.challenge_tokens += reward.challenge_tokens
        self.gems += reward.gems
        self.coins += reward.coins
        self.buckets_of_chum += reward.buckets_of_chum
        self.season_xp += reward.season_xp
        self.xp += reward.xp

    def __str__(self) -> str:
        return f"Challenge Tokens: {self.challenge_tokens}\nGems: {self.gems}\nCoins: {self.coins}\nBuckets of Chum: {self.buckets_of_chum}\nSeason XP: {self.season_xp}\nXP: {self.xp}"

    def calculate_hourly_rate(self, duration: float) -> Rewards:
        hourly_rate = Rewards(
            challenge_tokens=round(self.challenge_tokens / duration * 360000) / 100,
            gems=round(self.gems / duration * 360000) / 100,
            coins=round(self.coins / duration * 360000) / 100,
            buckets_of_chum=round(self.buckets_of_chum / duration * 360000) / 100,
            season_xp=round(self.season_xp / duration * 360000) / 100,
            xp=round(self.xp / duration * 360000) / 100,
        )

        return hourly_rate


@dataclass
class MacroModel:
    start_timestamp: float
    win_timestamps: List[float]
    rewards: Rewards
    rank_screenshot: BytesIO | None = None
