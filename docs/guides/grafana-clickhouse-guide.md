# Grafana + ClickHouse NetFlow Setup Guide

## Access Points

- **Grafana**: http://localhost:3000
- **ClickHouse Play UI**: http://localhost:8123/play

## Option 1: Use ClickHouse Play UI (Immediate, No Setup)

ClickHouse has a built-in query interface at **http://localhost:8123/play**

### Sample Queries:

**Traffic Over Time (Last Hour)**
```sql
SELECT 
    toStartOfMinute(timestamp) as time,
    sum(in_bytes) * 8 / 60 as bps
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 1 HOUR
GROUP BY time
ORDER BY time
```

**Top 20 Source IPs by Bandwidth**
```sql
SELECT 
    ipv4_src_addr as source,
    count() as flows,
    sum(in_bytes) as bytes,
    formatReadableSize(sum(in_bytes)) as readable_bytes
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 1 HOUR
GROUP BY source
ORDER BY bytes DESC
LIMIT 20
```

**Traffic by Protocol**
```sql
SELECT 
    multiIf(protocol=6,'TCP', protocol=17,'UDP', protocol=1,'ICMP', protocol=47,'GRE', toString(protocol)) as proto,
    count() as flow_count,
    sum(in_bytes) as total_bytes,
    formatReadableSize(sum(in_bytes)) as readable_bytes,
    sum(in_pkts) as total_packets
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 1 HOUR
GROUP BY proto
ORDER BY total_bytes DESC
```

**Top Destination Ports**
```sql
SELECT 
    l4_dst_port as port,
    count() as connections,
    sum(in_bytes) as bytes,
    formatReadableSize(sum(in_bytes)) as readable_bytes
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 1 HOUR 
  AND l4_dst_port > 0
GROUP BY port
ORDER BY connections DESC
LIMIT 30
```

**Traffic Matrix (Top Conversations)**
```sql
SELECT 
    ipv4_src_addr as source,
    ipv4_dst_addr as destination,
    count() as flows,
    sum(in_bytes) as bytes,
    formatReadableSize(sum(in_bytes)) as readable_bytes
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 1 HOUR
GROUP BY source, destination
ORDER BY bytes DESC
LIMIT 50
```

**Hourly Traffic Summary**
```sql
SELECT 
    toStartOfHour(timestamp) as hour,
    count() as total_flows,
    sum(in_bytes) as total_bytes,
    formatReadableSize(sum(in_bytes)) as readable_bytes,
    sum(in_pkts) as total_packets,
    count(DISTINCT ipv4_src_addr) as unique_sources,
    count(DISTINCT ipv4_dst_addr) as unique_destinations
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 24 HOUR
GROUP BY hour
ORDER BY hour DESC
```

## Option 2: Add ClickHouse to Grafana Manually

### Step 1: Install ClickHouse Plugin

The ClickHouse plugin couldn't be auto-installed due to network proxy. You have two options:

**A. Install from Grafana UI:**
1. Go to http://localhost:3000
2. Navigate to **Administration** → **Plugins**
3. Search for "ClickHouse"
4. Click **Install**

**B. Use Infinity/JSON datasource as workaround:**
1. Install "Infinity" plugin from Grafana UI
2. Configure it to query ClickHouse HTTP endpoint: http://localhost:8123
3. Use ClickHouse HTTP query format

### Step 2: Add ClickHouse Datasource

Once plugin is installed:

1. Go to **Connections** → **Data sources**
2. Click **Add data source**
3. Search for **ClickHouse**
4. Configure:
   - **Name**: NetFlow ClickHouse
   - **Server Address**: localhost
   - **Server Port**: 8123
   - **Protocol**: HTTP
   - **Username**: default
   - **Password**: (leave empty)
   - **Default Database**: netflow
5. Click **Save & Test**

### Step 3: Create Dashboard

1. Click **+ Create** → **Dashboard**
2. Click **Add visualization**
3. Select **NetFlow ClickHouse** datasource
4. Use the sample queries above
5. Configure visualization type (Time series, Table, Bar chart, etc.)

## Option 3: Use JSON API Datasource (Workaround)

If ClickHouse plugin won't install, use Grafana's built-in JSON API datasource:

1. Add **JSON API** datasource
2. URL: `http://localhost:8123/`
3. Use ClickHouse's HTTP interface with queries like:
```
/?query=SELECT+toStartOfMinute(timestamp)+as+time,sum(in_bytes)+as+bytes+FROM+netflow.flows+WHERE+timestamp+>=+now()-INTERVAL+1+HOUR+GROUP+BY+time+ORDER+BY+time+FORMAT+JSON
```

## Quick Dashboard Panels

### Panel 1: Real-time Traffic Rate
- Visualization: Time series
- Query: Traffic over time (see above)
- Refresh: 10s

### Panel 2: Top Talkers
- Visualization: Table
- Query: Top source IPs (see above)
- Refresh: 30s

### Panel 3: Protocol Distribution  
- Visualization: Pie chart
- Query: Traffic by protocol (see above)
- Refresh: 30s

### Panel 4: Port Activity
- Visualization: Bar gauge
- Query: Top destination ports (see above)
- Refresh: 30s

## Tips

- Use `formatReadableSize()` for human-readable byte counts
- Use `toStartOfMinute()`, `toStartOfHour()` for time grouping
- ClickHouse is extremely fast - complex queries return in milliseconds
- The Play UI at :8123/play has syntax highlighting and autocomplete
