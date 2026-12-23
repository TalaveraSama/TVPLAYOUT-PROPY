"""Conversiones que hace el servicio conv."""

from pathlib import Path

from nebula.settings.models import ActionSettings


def load(name: str) -> str:
    return (
        Path(__file__).with_name("actions").joinpath(f"{name}.xml").read_text("utf-8")
    )


ACTIONS = [
    ActionSettings(id=1, name="proxy", type="conv", settings=load("proxy")),
]
