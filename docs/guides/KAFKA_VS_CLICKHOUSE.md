# Kafka vs ClickHouse: When to Use Each for NetFlow Data

## Overview

Your NetFlow collector writes to **both** Kafka and ClickHouse simultaneously. This guide explains what each system is best for and when to use which one.

## Architecture

```
Network Devices (Routers/Switches)
    ↓ UDP:2055 (NetFlow v9 binary)
NetFlow Collector (/home/netflow_agent)
    ├─→ ClickHouse (SQL database, long-term storage)
    └─→ Kafka (message stream, real-time processing)
```

## System Comparison

| Feature | Kafka | ClickHouse |
|---------|-------|------------|
| **Type** | Message streaming platform | Column-oriented SQL database |
| **Access Pattern** | Stream/subscribe | Query/pull |
| **Latency** | Sub-second (<100ms) | Seconds (query dependent) |
| **Data Model** | Event stream | Relational tables |
| **Query Language** | None (consume messages) | SQL |
| **Storage** | Time-limited (days/weeks) | Long-term (months/years) |
| **Multiple Readers** | Many independent consumers | Concurrent queries |
| **Data Replay** | Yes (from any offset) | No (static data) |

## What Kafka Enables (That ClickHouse Can't)

### 1. Real-Time Event Processing (Sub-Second Latency)

**Kafka:**
```
Flow arrives → Kafka → Consumer reacts in <100ms
```

**ClickHouse:**
```
Flow arrives → ClickHouse → Query every N seconds (polling)
```

**Use Case:** Instant DDoS detection, immediate alerting, real-time IP blocking

**Example:**
```python
# Kafka real-time consumer
from kafka import KafkaConsumer

consumer = KafkaConsumer('netflow', ...)
for message in consumer:
    flow = message.value
    if flow['in_bytes'] > 1000000000:  # 1GB flow
        alert_ddos(flow['ipv4_src_addr'])  # Instant action
        block_ip(flow['ipv4_src_addr'])
```

### 2. Multiple Independent Consumers

**Kafka:** Many applications consume the SAME stream simultaneously without affecting each other

```
NetFlow → Kafka → ┬→ Security System (threat detection)
                  ├→ Billing System (usage tracking)
                  ├→ Capacity Planning (trend analysis)
                  ├→ Compliance Logger (audit trail)
                  └→ ML Pipeline (anomaly detection)
```

Each consumer:
- Reads at its own pace
- Has its own offset/position
- Doesn't impact other consumers
- Can start/stop independently

**ClickHouse:** Each application queries independently, putting load on the database

**Use Case:** Multiple teams/systems need the same data without coordination

### 3. Event Replay & Time Travel

**Kafka:** Rewind and replay events from any point in time

```python
# Replay last 24 hours of data
consumer.seek_to_timestamp(yesterday_timestamp)
for message in consumer:
    reprocess(message)
```

**ClickHouse:** Data is static once written. Can query historical data but can't "replay" events through processing logic.

**Use Cases:**
- Deploy new anomaly detection model → replay last week's data through it
- Bug found in consumer → fix code and reprocess from error point
- Test new ML model on historical data without querying database

### 4. Stream Processing Pipelines

**Kafka + Stream Processors (Flink, Spark Streaming, Kafka Streams):**

```
Kafka → Aggregate (10s windows) → Kafka → Enrich → Kafka → Alert
```

**Capabilities:**
- Windowed aggregations (flows per 10 seconds)
- Stateful processing (track connections, sessions)
- Complex event processing (detect multi-step patterns)
- Join multiple streams
- Continuous computation

**Example - Real-time aggregation:**
```python
# Apache Flink example
flows_stream.window(TumblingWindow.of(Time.seconds(10))) \
    .aggregate(lambda flows: sum(f['in_bytes'] for f in flows)) \
    .filter(lambda total: total > threshold) \
    .map(send_alert)
```

**ClickHouse:** Batch queries, not continuous stream processing

### 5. Event Ordering Guarantees

**Kafka:** Maintains strict order within partitions

```
Partition 0: Flow 1 (10:00:00.001) → Flow 2 (10:00:00.002) → Flow 3 (10:00:00.003)
             Always in this order
```

**ClickHouse:** No ordering guarantees between inserts

**Use Cases:**
- Session reconstruction
- Connection state tracking
- Sequential pattern detection
- Stateful processing

### 6. Decoupling & Easy Integration

**Kafka:** Write once, read many (without knowing consumers in advance)

```
NetFlow → Kafka ← New consumer added tomorrow
                  ← Another consumer next week
                  ← Third-party system anytime
```

**Benefits:**
- Add new consumers without touching the producer
- Remove consumers without affecting others
- Existing data available to new consumers (within retention)

**ClickHouse:** Need to know all destinations upfront and configure them in the collector

**Use Case:** Flexible architecture, easy to add new analytics/systems later

### 7. Backpressure Handling

**Kafka:** Consumers read at their own pace

- **Fast consumer:** Processes in real-time, low lag
- **Slow consumer:** Falls behind but catches up when ready
- **Stopped consumer:** Resumes from last position when restarted
- **Overwhelmed consumer:** Can't affect producer or other consumers

**ClickHouse:** All queries must complete or timeout

**Use Case:** Consumers with varying processing speeds or intermittent availability

### 8. Event-Driven Architectures

**Kafka:** Trigger downstream actions immediately

```
High traffic detected → Kafka → AWS Lambda → Auto-scale resources
Suspicious pattern    → Kafka → Webhook     → PagerDuty alert
Port scan detected    → Kafka → Function    → Update firewall
```

**ClickHouse:** Pull-based, need to continuously poll

**Use Case:** Real-time automation, immediate response to events

## What ClickHouse Enables (That Kafka Can't)

### 1. SQL Analytics & Complex Queries

**ClickHouse:**
```sql
-- Top 10 bandwidth consumers last hour
SELECT 
    ipv4_src_addr,
    sum(in_bytes) as total_bytes,
    count(*) as flows
FROM netflow.flows
WHERE timestamp > now() - INTERVAL 1 HOUR
GROUP BY ipv4_src_addr
ORDER BY total_bytes DESC
LIMIT 10;
```

**Kafka:** No query capability, only sequential consumption

### 2. Historical Trend Analysis

**ClickHouse:**
```sql
-- Traffic trends over last 30 days
SELECT 
    toStartOfDay(timestamp) as day,
    sum(in_bytes) / 1024 / 1024 / 1024 as GB
FROM netflow.flows
WHERE timestamp > now() - INTERVAL 30 DAY
GROUP BY day
ORDER BY day;
```

**Kafka:** Typically retains data for days, not months

### 3. Ad-Hoc Exploration

**ClickHouse:** Run any SQL query on demand
```sql
-- What ports is this IP connecting to?
SELECT DISTINCT l4_dst_port, count(*) as connections
FROM netflow.flows
WHERE ipv4_src_addr = '10.128.88.91'
  AND timestamp > now() - INTERVAL 1 DAY
GROUP BY l4_dst_port
ORDER BY connections DESC;
```

**Kafka:** Need to write consumer code for each analysis

### 4. Dashboards & Visualizations

**ClickHouse:** Perfect for Grafana, Superset, Tableau
- Real-time dashboard auto-refresh
- Complex aggregations
- Time-series charts
- Geographic visualizations

**Kafka:** Not designed for dashboard queries

### 5. Long-Term Data Retention

**ClickHouse:**
- Store months or years of data
- Compressed storage
- Cost-effective for historical data
- Instant access to any time period

**Kafka:**
- Designed for recent data (hours to weeks)
- Storage expensive for long-term retention
- Not optimized for historical queries

### 6. Data Joins & Correlation

**ClickHouse:**
```sql
-- Join with IP lookup table
SELECT 
    f.ipv4_src_addr,
    i.hostname,
    sum(f.in_bytes) as total_bytes
FROM netflow.flows f
LEFT JOIN ip_inventory i ON f.ipv4_src_addr = i.ip_address
WHERE timestamp > now() - INTERVAL 1 HOUR
GROUP BY f.ipv4_src_addr, i.hostname;
```

**Kafka:** Stream joins are complex, require stream processing frameworks

## Practical Examples for Your NetFlow Data

### Example 1: Real-Time DDoS Detection (Use Kafka)

```python
from kafka import KafkaConsumer
import json

consumer = KafkaConsumer(
    'netflow',
    bootstrap_servers=['localhost:9092'],
    value_deserializer=lambda m: json.loads(m.decode('utf-8'))
)

# Track flows per source IP in 10-second windows
flow_counts = {}

for message in consumer:
    flow = message.value
    src_ip = flow['ipv4_src_addr']
    
    flow_counts[src_ip] = flow_counts.get(src_ip, 0) + 1
    
    # Alert if >1000 flows from single IP in window
    if flow_counts[src_ip] > 1000:
        alert_ddos(src_ip)
        block_ip(src_ip)
```

**Why Kafka:** Sub-second detection and response

### Example 2: Top Talkers Report (Use ClickHouse)

```sql
-- Weekly bandwidth report
SELECT 
    ipv4_src_addr,
    sum(in_bytes) / 1024 / 1024 / 1024 as GB,
    count(*) as total_flows,
    count(DISTINCT ipv4_dst_addr) as unique_destinations
FROM netflow.flows
WHERE timestamp > now() - INTERVAL 7 DAY
GROUP BY ipv4_src_addr
ORDER BY GB DESC
LIMIT 20;
```

**Why ClickHouse:** Complex aggregation over historical data

### Example 3: Multiple Analytics Teams (Use Kafka)

```
NetFlow → Kafka → Security Team (Python consumer - threat detection)
                → Network Ops (Java consumer - capacity planning)  
                → Finance (Go consumer - usage billing)
                → Data Science (Spark - ML training)
```

Each team:
- Writes their own consumer
- Processes at their own pace
- Doesn't affect others
- Can replay data if needed

**Why Kafka:** Decoupled, flexible, independent consumers

### Example 4: Traffic Dashboard (Use ClickHouse + Grafana)

```sql
-- Panel 1: Traffic over time
SELECT 
    toStartOfMinute(timestamp) as time,
    sum(in_bytes) / 1024 / 1024 as MB_per_min
FROM netflow.flows
WHERE timestamp > now() - INTERVAL 1 HOUR
GROUP BY time
ORDER BY time;

-- Panel 2: Protocol distribution
SELECT 
    protocol,
    count(*) as flows
FROM netflow.flows
WHERE timestamp > now() - INTERVAL 5 MINUTE
GROUP BY protocol;

-- Panel 3: Top destinations
SELECT 
    ipv4_dst_addr,
    sum(in_bytes) as bytes
FROM netflow.flows
WHERE timestamp > now() - INTERVAL 10 MINUTE
GROUP BY ipv4_dst_addr
ORDER BY bytes DESC
LIMIT 10;
```

**Why ClickHouse:** SQL-based, perfect for Grafana, handles aggregations

### Example 5: Event Replay After Bug Fix (Use Kafka)

```python
# Bug discovered in anomaly detection code
# Fix bug, then replay last 24 hours

consumer = KafkaConsumer('netflow', ...)

# Seek to 24 hours ago
yesterday = int((datetime.now() - timedelta(days=1)).timestamp() * 1000)
partitions = consumer.assignment()
for partition in partitions:
    consumer.seek_to_timestamp({partition: yesterday})

# Reprocess with fixed code
for message in consumer:
    flow = message.value
    fixed_anomaly_detection(flow)  # Fixed code
```

**Why Kafka:** Can replay historical events through new logic

### Example 6: Geographic Traffic Analysis (Use ClickHouse)

```sql
-- Traffic by country last hour
SELECT 
    src_country,
    dst_country,
    count(*) as flows,
    sum(in_bytes) / 1024 / 1024 / 1024 as GB
FROM netflow.flows
WHERE timestamp > now() - INTERVAL 1 HOUR
  AND src_country != ''
  AND dst_country != ''
GROUP BY src_country, dst_country
ORDER BY GB DESC
LIMIT 50;
```

**Why ClickHouse:** Complex aggregations, GeoIP data already enriched and stored

## Decision Matrix: Which Should I Use?

### Use Kafka When You Need:

✅ **Real-time response** (<1 second latency)
- DDoS detection and mitigation
- Instant alerting
- Real-time blocking/filtering

✅ **Multiple independent consumers**
- Different teams need same data
- Multiple systems processing same events
- Add new consumers without changing producer

✅ **Event replay capability**
- Reprocess data with new logic
- Test new models on historical data
- Recovery from consumer failures

✅ **Stream processing pipelines**
- Windowed aggregations
- Stateful processing
- Complex event patterns
- Continuous computation

✅ **Event-driven architectures**
- Trigger immediate actions
- Webhooks and integrations
- Auto-scaling based on traffic
- Real-time automation

✅ **Integration with other systems**
- Forward to data lakes (S3, HDFS)
- Send to external services (Splunk, Elasticsearch)
- Connect to cloud platforms
- Kafka Connect ecosystem

### Use ClickHouse When You Need:

✅ **SQL analytics and reporting**
- Complex queries
- Aggregations and grouping
- Filtering and sorting
- Ad-hoc analysis

✅ **Historical trend analysis**
- Long-term patterns
- Month-over-month comparisons
- Capacity planning
- Traffic trends

✅ **Dashboards and visualizations**
- Grafana dashboards
- Superset reports
- Executive summaries
- Real-time monitoring (with refresh)

✅ **Data exploration**
- Investigate incidents
- Security analysis
- Network troubleshooting
- Interactive queries

✅ **Long-term storage**
- Months or years of data
- Compliance and audit
- Historical reference
- Forensic analysis

✅ **Complex correlations**
- Join with other tables
- Multi-dimensional analysis
- Statistical queries
- Business intelligence

## Best Practice: Use Both!

Your current architecture gives you the best of both worlds:

```
NetFlow Collector
    ├─→ Kafka (real-time streaming, immediate actions)
    └─→ ClickHouse (historical analysis, SQL queries)
```

**Kafka for:**
- Live monitoring and alerting
- Real-time automation
- Feeding other systems
- Stream processing

**ClickHouse for:**
- Reports and dashboards
- Historical analysis
- Ad-hoc queries
- Long-term trends

## Common Patterns

### Pattern 1: Real-Time + Historical

```
Kafka consumer → Detect anomaly in real-time
                ↓
ClickHouse ← Query historical context for investigation
```

### Pattern 2: Stream Processing + Storage

```
Kafka → Flink (aggregate/enrich) → Kafka → Multiple consumers
                                          ↓
                                    ClickHouse (also stores raw data)
```

### Pattern 3: Hot + Cold Path

```
Kafka (hot path) → Real-time alerts, immediate actions
ClickHouse (cold path) → Analysis, reports, dashboards
```

## Monitoring Your Setup

### Check Kafka Status
```bash
# Message count
docker exec kafka kafka-run-class kafka.tools.GetOffsetShell \
  --broker-list localhost:9093 --topic netflow

# Consumer lag
docker exec kafka kafka-consumer-groups \
  --bootstrap-server localhost:9093 \
  --describe --group <group-name>
```

### Check ClickHouse Status
```bash
# Flow count and latest
docker exec clickhouse-server clickhouse-client --query \
  "SELECT count(*) as total, max(timestamp) as latest FROM netflow.flows"

# Recent activity
docker exec clickhouse-server clickhouse-client --query \
  "SELECT count(*) FROM netflow.flows WHERE timestamp > now() - INTERVAL 1 MINUTE"
```

## Summary

| Scenario | Use This | Why |
|----------|----------|-----|
| Need answer in <1 second | Kafka | Stream processing, immediate consumption |
| Need to run SQL query | ClickHouse | SQL database with query engine |
| Multiple teams need same data | Kafka | Independent consumers |
| Want to visualize in Grafana | ClickHouse | SQL-based queries |
| Need to replay events | Kafka | Offset management, time travel |
| Need data from 6 months ago | ClickHouse | Long-term storage |
| Trigger immediate action | Kafka | Event-driven, real-time |
| Generate weekly report | ClickHouse | Historical aggregations |
| Feed ML pipeline | Kafka | Stream to processing framework |
| Ad-hoc investigation | ClickHouse | Interactive SQL queries |

**Your dual-output architecture is optimal** - you get real-time streaming capabilities AND powerful SQL analytics! 🎉
