import io, os, socket, redis, requests
from PIL import Image

r = redis.Redis(decode_responses=True, protocol=2)
me = f"{socket.gethostname()}-{os.getpid()}"
os.makedirs("thumbnails", exist_ok=True)
try:
    r.xgroup_create("jobs", "workers", id="0", mkstream=True)
except redis.ResponseError as e:
    if "BUSYGROUP" not in str(e):
        raise

while True:
    for _, messages in r.xreadgroup("workers", me, {"jobs": ">"}, count=1, block=2000) or []:
        for msg_id, data in messages:
            key = f"job:{data['id']}"
            r.hset(key, mapping={"status": "running", "worker": me})
            try:
                res = requests.get(r.hget(key, "url"), timeout=20)
                res.raise_for_status()
                img = Image.open(io.BytesIO(res.content)).convert("RGB")
                img.thumbnail((200, 200))
                img.save(f"thumbnails/{data['id']}.jpg")
                r.hset(key, "status", "done")
                r.xack("jobs", "workers", msg_id)
            except Exception as e:
                r.hset(key, mapping={"status": "failed", "error": str(e)})
