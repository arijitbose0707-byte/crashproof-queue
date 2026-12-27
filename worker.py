import io, os, socket, threading, time, redis, requests
from PIL import Image

r = redis.Redis(host=os.getenv("REDIS_HOST", "localhost"), password=os.getenv("REDIS_PASSWORD"), decode_responses=True, protocol=2)
me = f"{socket.gethostname()}-{os.getpid()}"
os.makedirs("thumbnails", exist_ok=True)
try:
    r.xgroup_create("jobs", "workers", id="0", mkstream=True)
except redis.ResponseError as e:
    if "BUSYGROUP" not in str(e):
        raise

def heartbeat(msg_id, stop):  # "I'm still working on it"
    while not stop.wait(10):
        r.xclaim("jobs", "workers", me, 0, [msg_id], justid=True)

def next_job():
    # first, take over a job that has had no heartbeat for 30s
    old = r.xautoclaim("jobs", "workers", me, 30000, "0-0", count=1)[1]
    if old:
        return old[0]
    new = r.xreadgroup("workers", me, {"jobs": ">"}, count=1, block=2000)
    return new[0][1][0] if new else None

def finish(msg_id):
    r.xack("jobs", "workers", msg_id)

def bury(job_id, msg_id):
    r.hset(f"job:{job_id}", "status", "dead")
    r.rpush("dead", job_id)
    finish(msg_id)

while True:
    job = next_job()
    if not job:
        continue
    msg_id, job_id = job[0], job[1]["id"]
    key = f"job:{job_id}"
    if r.hget(key, "status") == "done":
        finish(msg_id)
        continue
    attempts = r.hincrby(key, "attempts", 1)
    if attempts > 3:
        bury(job_id, msg_id)
        continue
    r.hset(key, mapping={"status": "running", "worker": me})
    stop = threading.Event()
    threading.Thread(target=heartbeat, args=(msg_id, stop), daemon=True).start()
    try:
        time.sleep(int(os.getenv("DELAY", "0")))  # for testing only
        if r.hget(key, "type") == "report":
            time.sleep(180)  # slow 3 minute job
            r.set(f"report:{job_id}", "report ready")
        else:
            res = requests.get(r.hget(key, "url"), timeout=20)
            res.raise_for_status()
            img = Image.open(io.BytesIO(res.content)).convert("RGB")
            img.thumbnail((200, 200))
            buf = io.BytesIO()
            img.save(buf, "JPEG")
            r.set(f"thumb:{job_id}", buf.getvalue())  # one key per job
        r.hset(key, "status", "done")
        finish(msg_id)
    except Exception as e:
        r.hset(key, mapping={"status": "failed", "error": str(e)})
        if attempts >= 3:
            bury(job_id, msg_id)
    finally:
        stop.set()
