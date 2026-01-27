# Superset + ClickHouse Connection Guide

## Problem Identified

The Apache Superset Docker image does not include the ClickHouse database drivers by default. When trying to connect to ClickHouse, you would get a "Could not load database driver" error.

## Solution Implemented

Created a custom Dockerfile that extends the official Superset image and installs the required ClickHouse drivers with proper version constraints to avoid SQLAlchemy compatibility issues.

### Files Modified

1. **Dockerfile.superset** - Custom Dockerfile with ClickHouse drivers
2. **docker-compose-superset.yml** - Updated to build from custom Dockerfile

## Current Status

✓ Superset container is running with ClickHouse support  
✓ ClickHouse database is accessible (11.7+ million flow records)  
✓ SQLAlchemy 1.4.54 (compatible with Superset)  
✓ clickhouse-sqlalchemy 0.2.9 installed  
✓ clickhouse-driver 0.2.9 installed  

## Connecting to ClickHouse in Superset

### Step 1: Access Superset

Open your browser: **http://localhost:8088**

Login credentials:
- **Username**: admin
- **Password**: admin

### Step 2: Add ClickHouse Database Connection

1. Click on **Settings** (⚙️) icon in the top right
2. Select **Database Connections**
3. Click **+ Database** button
4. Select **Other** from the supported databases list

### Step 3: Enter Connection Details

**Display Name**: NetFlow ClickHouse

**SQLAlchemy URI**: 
```
clickhouse+native://default@localhost:9000/netflow
```

**Alternative URIs** (if the above doesn't work):
```
clickhouse://default@localhost:8123/netflow
```

6. Click **Test Connection** - should show "Connection looks good!"
7. Click **Connect** to save

### Step 4: Create Dataset

1. Go to **Data** → **Datasets**
2. Click **+ Dataset**
3. Select:
   - **Database**: NetFlow ClickHouse
   - **Schema**: netflow
   - **Table**: flows
4. Click **Create Dataset and Create Chart**

## Sample Queries for SQL Lab

Once connected, you can use SQL Lab for ad-hoc queries:

### Traffic Over Time (Last Hour)
```sql
SELECT 
    toStartOfMinute(timestamp) as time,
    sum(in_bytes) * 8 / 60 as bps
FROM flows
WHERE timestamp >= now() - INTERVAL 1 HOUR
GROUP BY time
ORDER BY time
```

### Top 20 Source IPs by Bandwidth
```sql
SELECT 
    ipv4_src_addr as source,
    count() as flows,
    sum(in_bytes) as bytes,
    formatReadableSize(sum(in_bytes)) as readable_bytes
FROM flows
WHERE timestamp >= now() - INTERVAL 1 HOUR
GROUP BY source
ORDER BY bytes DESC
LIMIT 20
```

### Traffic by Protocol
```sql
SELECT 
    multiIf(protocol=6,'TCP', protocol=17,'UDP', protocol=1,'ICMP', toString(protocol)) as proto,
    count() as flow_count,
    sum(in_bytes) as total_bytes
FROM flows
WHERE timestamp >= now() - INTERVAL 1 HOUR
GROUP BY proto
ORDER BY total_bytes DESC
```

### Top Destination Ports
```sql
SELECT 
    l4_dst_port as port,
    count() as connections,
    sum(in_bytes) as bytes
FROM flows
WHERE timestamp >= now() - INTERVAL 1 HOUR 
  AND l4_dst_port > 0
GROUP BY port
ORDER BY connections DESC
LIMIT 30
```

## Troubleshooting

### If connection fails:

1. **Check ClickHouse is running**:
```bash
docker ps | grep clickhouse
```

2. **Test ClickHouse HTTP interface**:
```bash
curl http://localhost:8123/
```
Should return: `Ok.`

3. **Verify connectivity from Superset container**:
```bash
docker exec superset curl http://localhost:8123/
```

4. **Check Superset logs**:
```bash
docker logs superset --tail 100
```

5. **Rebuild Superset if needed**:
```bash
docker compose -f docker-compose-superset.yml down
docker compose -f docker-compose-superset.yml build --no-cache
docker compose -f docker-compose-superset.yml up -d
```

## Technical Details

- **Superset Version**: Latest (apache/superset:latest)
- **ClickHouse Driver**: clickhouse-sqlalchemy 0.2.9
- **SQLAlchemy**: 1.4.54 (pinned to avoid breaking changes)
- **Connection Protocol**: Native (port 9000) or HTTP (port 8123)
- **Network Mode**: host (allows direct localhost access)

## Next Steps

Once connected, you can:

1. **Create dashboards** with multiple charts
2. **Set up alerts** for traffic anomalies
3. **Schedule reports** via email
4. **Configure row-level security** if needed
5. **Use SQL Lab** for ad-hoc analysis

## Resources

- Superset Documentation: https://superset.apache.org/docs/intro
- ClickHouse SQL Reference: https://clickhouse.com/docs/en/sql-reference/
- NetFlow Data Schema: See [README.md](README.md) for flow table structure
