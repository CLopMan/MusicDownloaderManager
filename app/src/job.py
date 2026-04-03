import asyncio
from enum import Enum
from datetime import datetime, timezone


class JobStatus(str, Enum):
    pending = "pending"
    running = "running"
    done    = "done"
    failed  = "failed"

class Job:
    def __init__(self, job_id: str, playlist: str):
        self.job_id = job_id
        self.playlist = playlist
        self.status = JobStatus.pending
        self.zip_path: str | None = None
        self.error: str | None = None
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.finished_at: str | None = None
        self._waiters: list[asyncio.Future] = []

    def notify_waiters(self):
        for fut in self._waiters:
            if not fut.done():
                fut.set_result(self.status)
        self._waiters.clear()

    async def wait_for_completion(self) -> JobStatus:
        loop = asyncio.get_event_loop()
        fut: asyncio.Future = loop.create_future()
        self._waiters.append(fut)

        if self.status in (JobStatus.done, JobStatus.failed):
            return self.status

        return await fut

