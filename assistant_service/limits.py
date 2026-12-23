"""Bound concurrent provider calls and request volume without unbounded waiting."""

import asyncio
from contextlib import asynccontextmanager
from time import time

from redis.exceptions import RedisError

# Inspect both counters and reserve one request atomically across replicas.
_RESERVE = """
local retry = 0
for index = 1, #KEYS do
    local offset = (index - 1) * 2
    if tonumber(redis.call('GET', KEYS[index]) or '0') >= tonumber(ARGV[offset + 1]) then
        retry = math.max(retry, tonumber(ARGV[offset + 2]))
    end
end
if retry > 0 then
    return retry
end
for index = 1, #KEYS do
    local count = redis.call('INCR', KEYS[index])
    if count == 1 then
        redis.call('EXPIRE', KEYS[index], tonumber(ARGV[(index - 1) * 2 + 2]))
    end
end
return 0
"""


class Admission:
    def __init__(self, concurrency, queue_size, queue_wait):
        self.slots = asyncio.Semaphore(concurrency)
        self.capacity = concurrency + queue_size
        self.wait = queue_wait
        self.pending = 0

    @asynccontextmanager
    async def enter(self):
        if self.pending >= self.capacity:
            yield False
            return
        self.pending += 1
        try:
            try:
                async with asyncio.timeout(self.wait):
                    await self.slots.acquire()
            except TimeoutError:
                yield False
                return
            try:
                yield True
            finally:
                self.slots.release()
        finally:
            self.pending -= 1


class ProviderBudget:
    def __init__(self, per_minute, per_day, redis=None):
        self.redis = redis
        self.windows = ((60, per_minute), (86400, per_day))
        self.local = {}

    async def reserve(self):
        now = int(time())
        counters = [
            (seconds, now // seconds, maximum, seconds - (now % seconds))
            for seconds, maximum in self.windows
        ]
        if self.redis is not None:
            keys = [f"portfolio:gemini:{seconds}:{bucket}" for seconds, bucket, _, _ in counters]
            args = [item for _, _, maximum, retry in counters for item in (maximum, retry)]
            try:
                return await self.redis.eval(_RESERVE, len(keys), *keys, *args)
            except RedisError as error:
                raise RuntimeError("Provider quota store unavailable.") from error

        current = [
            (seconds, bucket, self.local.get((seconds, bucket), 0), maximum, retry)
            for seconds, bucket, maximum, retry in counters
        ]
        retry = max((wait for _, _, count, maximum, wait in current if count >= maximum), default=0)
        if retry:
            return retry
        self.local = {(seconds, bucket): count + 1 for seconds, bucket, count, _, _ in current}
        return 0
