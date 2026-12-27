# crashproof-queue
## Architecture

## Architecture

```mermaid
flowchart TD
 U[Browser] -->|port 8000| A[API and dashboard on VM A]
 A --> R[(Redis Streams on VM A, private)]
 R --> W1[1 worker on VM A]
 R -->|private network| W2[2 workers on VM B]
```

