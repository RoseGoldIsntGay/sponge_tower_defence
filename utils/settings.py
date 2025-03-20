from dataclasses import dataclass
from os import getenv


def env(key: str) -> str:
    value = getenv(key)

    if value is None:
        raise ValueError(f"Environment variable {key} is not set")

    return value


@dataclass
class Settings:
    webhook_url: str
