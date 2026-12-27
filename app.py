import os, uuid, redis
from fastapi import FastAPI

r = redis.Redis(host=os.getenv("REDIS_HOST", "localhost"), password=os.getenv("REDIS_PASSWORD"), decode_responses=True, protocol=2)
app = FastAPI()

@app.post("/jobs")
def submit(url: str = "", type: str = "thumbnail"):
    job_id = uuid.uuid4().hex
    p = r.pipeline()  # save both together
    p.hset(f"job:{job_id}", mapping={"status": "queued", "url": url, "type": type})
    p.xadd("jobs", {"id": job_id})
    p.execute()
    return {"id": job_id}

@app.get("/jobs/{job_id}")
def status(job_id: str):
    return r.hgetall(f"job:{job_id}")
