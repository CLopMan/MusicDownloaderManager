import os
import zipfile
import asyncio
import uuid
import logging

from fastapi import FastAPI, Request, HTTPException
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from typing import Dict
from datetime import datetime, timezone, timedelta

from download import Downloader
from job import Job, JobStatus

app = FastAPI()

templates = Jinja2Templates(directory="templates")

app.mount("/static", StaticFiles(directory="static"), name="static")

PLAYLIST: str = "https://www.youtube.com/playlist?list=PLL6MEi43jdtJP_Ac60nOpcRiYJuIkFCPu"

jobs: Dict[str, Job] = {}

log = logging.Logger("Api")

async def run_job(job: Job):
    job.status = JobStatus.running
    print(f"[run_job]{job.job_id} - started")
    try:
        loop = asyncio.get_event_loop()
        downloader = Downloader()
        folder = await loop.run_in_executor(None, downloader.download, job.playlist)
        zip_path = f"{folder}.zip"
        with zipfile.ZipFile(zip_path, "w") as z:
            for f in os.listdir(folder):
                z.write(f"{folder}/{f}")

        job.zip_path = zip_path
        job.status = JobStatus.done
    except Exception as e:
        job.error = str(e)
        job.status = JobStatus.failed
        job.notify_waiters()
    finally:
        job.finished_at = datetime.now(timezone.utc).isoformat()
        job.notify_waiters()
        print(f"[run_job]{job.job_id} - finished")

JOB_TTL_HOURS = 24

async def cleanup_jobs():
    while True:
        await asyncio.sleep(60 * 60)  # run every hour
        cutoff = datetime.now(timezone.utc) - timedelta(hours=JOB_TTL_HOURS)
        to_delete = [
            job_id for job_id, job in jobs.items()
            if job.status in (JobStatus.done, JobStatus.failed)
            and job.finished_at
            and datetime.fromisoformat(job.finished_at) < cutoff
        ]
        for job_id in to_delete:
            del jobs[job_id]
        if to_delete:
            log.info(f"[cleanup] removed {len(to_delete)} expired jobs")


@app.on_event("startup")
async def startup():
    asyncio.create_task(cleanup_jobs())


@app.get("/")
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/jobs")
async def create_job(playlist: str = PLAYLIST):
    """Start a download job and return its ID immediately."""
    job_id = str(uuid.uuid4())
    job = Job(job_id=job_id, playlist=playlist)
    jobs[job_id] = job
    asyncio.create_task(run_job(job))
    return {"job_id": job_id, "status": job.status}

@app.get("/jobs/{job_id}/stream")
async def stream_job(job_id: str):
    """
    Server-Sent Events endpoint.
    Sends a status event immediately, then again when the job reaches a terminal state.
    The browser closes the connection automatically on done/failed.
    """
    log.info(f"Getting job: {job_id}")
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    async def event_generator():
        yield f"data: {job.status.value}\n\n"
        if job.status not in (JobStatus.done, JobStatus.failed):
            log.info("Waiting for download to complete")
            final_status = await job.wait_for_completion()
            yield f"data: {final_status.value}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/jobs/{job_id}/download")
def download_job(job_id: str):
    """Download the ZIP for a completed job."""
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != JobStatus.done:
        raise HTTPException(status_code=409, detail=f"Job is not done yet (status: {job.status})")
    if not job.zip_path or not os.path.exists(job.zip_path):
        raise HTTPException(status_code=500, detail="Output file missing")
    return FileResponse(job.zip_path, media_type="application/zip", filename="files.zip")

@app.get("/download")
def download(request: Request):
    d = Downloader()
    path = d.download(PLAYLIST)
    zip_path = f"{path}.zip"

    with zipfile.ZipFile(zip_path, "w") as z:
        for f in os.listdir(path):
            z.write(f"{path}/{f}")

    return FileResponse(
            zip_path,
            media_type="application/zip",
            filename="files.zip"
        )
