import asyncio
from types import SimpleNamespace

import pytest
from telegram import Update, User

from bot.concurrency import PerUserUpdateProcessor



def _make(user_id: int) -> Update:
    update = Update(update_id=user_id)
    update._effective_user = User(id=user_id, first_name="u", is_bot=False)
    return update


@pytest.mark.asyncio
async def test_users_run_in_parallel_but_each_user_in_order():
    proc = PerUserUpdateProcessor(10)
    log: list[str] = []
    gate = asyncio.Event()

    async def slow(name: str) -> None:
        log.append(f"start {name}")
        await gate.wait()
        log.append(f"end {name}")

    async def fast(name: str) -> None:
        log.append(f"run {name}")

    tasks = [
        asyncio.create_task(proc.process_update(_make(1), slow("a1"))),
        asyncio.create_task(proc.process_update(_make(1), fast("a2"))),
        asyncio.create_task(proc.process_update(_make(2), fast("b1"))),
    ]
    await asyncio.sleep(0.01)
    # user 2 was not held up by user 1's slow update; user 1's second update waits for the first
    assert log == ["start a1", "run b1"]
    gate.set()
    await asyncio.gather(*tasks)
    assert log == ["start a1", "run b1", "end a1", "run a2"]
    assert proc._locks == {} and proc._waiting == {}


@pytest.mark.asyncio
async def test_updates_without_a_user_still_run():
    proc = PerUserUpdateProcessor(2)
    done = SimpleNamespace(flag=False)

    async def job() -> None:
        done.flag = True

    await proc.process_update(Update(update_id=5), job())
    assert done.flag
