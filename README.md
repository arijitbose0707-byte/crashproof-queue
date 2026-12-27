# crashproof-queue
## Architecture

```mermaid
flowchart TD
  C[Client] --> A[API on VM A]
  A --> R[(Redis Streams on VM A)]
  R --> W1[Worker on VM A]
  R -.-> W2[More workers on VM B - planned]
  W1 --> T[Thumbnails on VM A disk]
  W2 -.-> S[Shared storage - planned]
```

Solid lines are built. Dotted lines are planned.
