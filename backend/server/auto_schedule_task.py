"""Keep the rolling 24/7 schedules topped up in the background."""

from __future__ import annotations

import asyncio

import nebula
from nebula.helpers.auto_schedule import list_states, top_up_channel
from server.background import BackgroundTask


class AutoScheduleTask(BackgroundTask):
    """Add events whenever the programmed horizon gets close.

    The state files are created by the ``auto-schedule`` API endpoint. If there
    is no file (or the user generates a schedule with ``auto_extend`` off)
    this does nothing.
    """

    async def run(self) -> None:
        # Give the server and the settings time to finish starting.
        await asyncio.sleep(15)
        while True:
            await self.main()
            await asyncio.sleep(60)

    async def main(self) -> None:
        for state in list_states():
            try:
                await top_up_channel(state)
            except Exception:
                nebula.log.traceback(
                    f"Auto-schedule top-up failed for channel {state.get('id_channel')}"
                )


auto_schedule_task = AutoScheduleTask()
