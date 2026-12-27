import os, time, uuid, redis
r = redis.Redis(password=os.getenv("REDIS_PASSWORD"), decode_responses=True, protocol=2)
url = "http://172.16.0.4:8000/thumbs/bench"  # our own image, so internet speed doesn't matter
ids = [uuid.uuid4().hex for _ in range(500)]
p = r.pipeline()
for i in ids:
    p.hset(f"job:{i}", mapping={"status": "queued", "url": url, "type": "thumbnail"})
    p.xadd("jobs", {"id": i})
start = time.time()
p.execute()
while True:
    p = r.pipeline()
    for i in ids:
        p.hget(f"job:{i}", "status")
    s = p.execute()
    if all(x in ("done", "dead") for x in s):
        break
    time.sleep(1)
print(f"{s.count('done')} done, {s.count('dead')} dead, {time.time() - start:.1f} seconds")
