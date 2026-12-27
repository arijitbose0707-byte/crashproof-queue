# CrashProof Job Queue

Submit a job, a worker processes it, and if that worker dies, another one finishes it.

**Live:** http://20.24.65.188:8000

## Architecture

```mermaid
flowchart TD
 U[Browser] -->|port 8000| A[API and dashboard on VM A]
 A --> R[(Redis Streams on VM A, private)]
 R --> W1[1 worker on VM A]
 R -->|private network| W2[2 workers on VM B]
```

## How it survives failures
- Workers run as systemd services and restart automatically.
- A busy worker sends a heartbeat every 10s. After 30s of silence, another worker takes over its job.
- A job gets 3 attempts, then goes to a dead list.
- Finished jobs are skipped, and each job has one result key, so reruns don't create duplicates.
- Redis saves writes to disk (AOF, every second).

## Curve ball: 3-minute jobs
Slow jobs must not look like dead workers. The heartbeat keeps a busy job claimed. Tested: a 180s job finished with 1 attempt.

## Tests
- Killed a worker mid-job: another finished it on attempt 2.
- Killed Redis after sending 3 jobs: all completed.
- 500 jobs: 21.2s with 1 worker, 9.1s with 3 (`bench.py`).

## Limitations
- VM A is a single point of failure (API and Redis).
- No login or HTTPS, so anyone can submit jobs.

## AI use
Claude helped plan and draft the code.
