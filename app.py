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
    return r"""<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>CrashProof Job Queue</title>
<style>
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,sans-serif;background:#0b1020;color:#e8ecf8}
main{max-width:640px;margin:auto;padding:24px 16px}
h1{margin:0;font-size:28px;background:linear-gradient(90deg,#5eead4,#a78bfa);-webkit-background-clip:text;background-clip:text;color:transparent}
h2{font-size:15px;color:#98a2c3;margin:24px 0 8px}
.sub{color:#98a2c3;margin:6px 0 18px}
.card{background:#151c33;border:1px solid #27304f;border-radius:14px;padding:14px}
input{width:100%;padding:12px;border-radius:10px;border:1px solid #27304f;background:#0b1020;color:#e8ecf8;font-size:15px}
.row{display:flex;gap:10px;margin-top:10px}
button{flex:1;padding:12px;border:0;border-radius:10px;font-weight:700;font-size:15px;background:#5eead4;color:#06231f}
button+button{background:#a78bfa;color:#1c1033}
button:active{transform:scale(.97)}
.grid{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-top:16px}
.stat{grid-column:span 2;text-align:center}
.stat:nth-child(n+4){grid-column:span 3}
.stat b{display:block;font-size:30px}
.stat span{font-size:12px;color:#98a2c3;text-transform:uppercase}
.job{display:flex;justify-content:space-between;gap:10px;margin-bottom:8px;font-family:monospace}
.job em{color:#fbbf24;font-style:normal}
#thumb{display:none;margin-top:10px;border-radius:10px;max-width:200px}
</style>
<main>
<h1>CrashProof Job Queue</h1>
<p class=sub>Kill a worker. The job still gets done.</p>
<div class=card>
<input id=u value="https://picsum.photos/800">
<div class=row><button onclick="send('thumbnail')">Make thumbnail</button><button onclick="send('report')">3-minute report</button></div>
<div id=msg class=sub style="margin:10px 0 0"></div>
<img id=thumb alt="your thumbnail">
</div>
<div class=grid id=stats></div>
<h2>RUNNING NOW</h2>
<div id=running></div>
</main>
<script>
const colors={queued:'#60a5fa',running:'#fbbf24',done:'#4ade80',failed:'#fb923c',dead:'#f87171'};
let mine=null;
function el(tag,text,cls){const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;return e}
async function send(type){
  const res=await fetch('/jobs?type='+type+'&url='+encodeURIComponent(u.value),{method:'POST'});
  mine={id:(await res.json()).id,type:type};
  thumb.style.display='none';
  load();
}
async function load(){
  const d=await (await fetch('/stats')).json();
  stats.replaceChildren(...Object.entries(d.counts).map(([k,v])=>{
    const c=el('div','','card stat'), n=el('b',v);
    n.style.color=colors[k];
    c.append(n,el('span',k));
    return c;
  }));
  running.replaceChildren(...d.running.map(x=>{
    const c=el('div','','card job');
    c.append(el('em',x.worker),el('span',x.job.slice(0,8)));
    return c;
  }));
  if(!d.running.length) running.append(el('div','All quiet. Send a job.','card'));
  if(mine){
    const j=await (await fetch('/jobs/'+mine.id)).json();
    msg.textContent='Your job '+mine.id.slice(0,8)+': '+j.status+(j.worker?' on '+j.worker:'');
    if(j.status==='done'&&mine.type==='thumbnail'){
      if(thumb.style.display!=='block'){thumb.src='/thumbs/'+mine.id;thumb.style.display='block'}
    }
  }
}
load();setInterval(load,2000);
</script>"""
