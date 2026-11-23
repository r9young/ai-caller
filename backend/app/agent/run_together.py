"""Run several loops together; when one ends (or fails), stop the others."""

import asyncio
from collections.abc import Coroutine
from typing import Any


async def run_until_first_done(*coros: Coroutine[Any, Any, None]) -> None:
    tasks = [asyncio.create_task(c) for c in coros]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()  # re-raise if a loop failed
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
