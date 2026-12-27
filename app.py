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

from collections import Counter
from fastapi.responses import HTMLResponse, Response

raw = redis.Redis(password=os.getenv("REDIS_PASSWORD"), protocol=2)

@app.get("/stats")
def stats():
    keys = list(r.scan_iter("job:*", count=1000))
    p = r.pipeline()
    for k in keys:
        p.hmget(k, "status", "worker")
    rows = p.execute()
    counts = Counter(s for s, _ in rows)
    running = [{"job": k[4:], "worker": w} for k, (s, w) in zip(keys, rows) if s == "running"]
    return {"counts": {s: counts[s] for s in ["queued", "running", "done", "failed", "dead"]}, "running": running}

@app.get("/thumbs/{job_id}")
def thumb(job_id: str):
    data = raw.get(f"thumb:{job_id}")
    return Response(data, media_type="image/jpeg") if data else Response(status_code=404)

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """<meta name=viewport content="width=device-width">
<body style="font-family:sans-serif"><h1>CrashProof Job Queue</h1>
<pre id=out style="font-size:20px">loading...</pre>
<script>
async function load(){
  const d = await (await fetch('/stats')).json();
  let t = Object.entries(d.counts).map(([k,v]) => k + ': ' + v).join('\\n');
  t += '\\n\\nRunning now:\\n' + d.running.map(x => x.worker + ' -> ' + x.job).join('\\n');
  out.textContent = t;
}
load(); setInterval(load, 2000);
</script>"""
