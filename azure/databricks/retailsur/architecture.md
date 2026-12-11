# RetailSur — Streaming and orchestration design

**Status: design only.** The notebook uses batch Spark to construct event messages and demonstrate window semantics. No Kafka producer, broker, streaming query, checkpoint recovery test or Airflow DAG execution has taken place.

## Streaming

```mermaid
flowchart LR
  POS["Store terminals"] --> K["Kafka — sales"]
  HB["Store heartbeat"] --> H["Kafka — heartbeat"]
  K --> B["Raw Delta Bronze"]
  H --> B
  K --> S["Spark Structured Streaming"]
  H --> S
  D["Historical demand + store hours + periodic clock"] --> S
  S --> A["Kafka — alerts"]
  A --> R["Operational review / notification"]
  B --> L["Batch reconciliation — Silver / Gold"]
```

| Topic | Partition key | Role |
|---|---|---|
| retailsur.ventas | store + product | Transaction events |
| retailsur.heartbeat | store | Connectivity and ingestion health |
| retailsur.alertas | store + product | Anomaly episodes |

The historical sample yields 103,093 unique event identifiers, 100,444 sale lines, 2,649 return lines, 5.42 events per active minute and a peak of 28 per minute. In 23,596 observed same-day, same-store, same-product consecutive sale-line intervals, the median is 207.05 minutes and the approximate p95 is 619.48 minutes. These intervals exclude groups with fewer than two sale lines per day and do not establish stockout ground truth.

A five-second evaluation cadence is proposed, with rotation-specific rolling observation thresholds and a periodic evaluator that also checks keys with no new sales. A four-hour window is an exploratory baseline, not a validated universal threshold. A 15-second event-time watermark is a provisional lateness allowance; actual delay distributions must be measured. Heartbeats alone do not prove stock availability. An alert should be issued within 60 seconds of the anomaly condition becoming true, subject to latency testing, not necessarily within 60 seconds of a physical stockout.

At-least-once delivery with stable business event IDs, deduplication, checkpointed progress and idempotent outputs is proposed. Original events must persist independently of late-event filtering. Overlapping windows must not be summed as financial totals. Alert identities should represent anomaly episodes, not each evaluation. CSV and Kafka ingestion must reconcile shared business identities.

## Daily batch orchestration

```mermaid
flowchart TD
  A["06:00 Europe/Madrid — previous business day"] --> B["Load Bronze"]
  B --> C["Clean sales"]
  B --> D["Integrate customers"]
  C --> E["Enrich Silver and quarantine"]
  D --> E
  E --> F["Silver quality and coverage gate"]
  F --> G["Daily net revenue"]
  F --> H["Monthly top margin products"]
  F --> I["Monthly average basket"]
  G --> J["Gold reconciliation gate"]
  H --> J
  I --> J
  J --> K["Publish certified or provisional output"]
```

Proposed schedule: 0 6 * * *, Europe/Madrid; three additional retries for transient technical failures, five-minute delay, one active run. Deterministic critical quality failures block publication and notify the responsible owner rather than automatically retrying. Incomplete source coverage permits clearly marked provisional reporting only. A real DAG would need independently callable Databricks tasks, parameterized dates, safe incremental writes, persisted run evidence and a publication boundary. Airflow is not required for the historical notebook to run.
