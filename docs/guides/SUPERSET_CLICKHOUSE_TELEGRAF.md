# Superset + ClickHouse Telegraf Integration

## Overview
This document describes how to use Superset to visualize Telegraf metrics stored in ClickHouse.

## Setup Summary

### ✅ Completed Configuration

1. **ClickHouse Database**: `telegraf` - Stores metrics from Telegraf
2. **Superset Connection**: "ClickHouse Telegraf" - Configured and ready to use
3. **Data Source**: Telegraf is exporting metrics to `/tmp/clickhouse_metrics.jsonl`

## Accessing Superset

**URL**: http://localhost:8088  
**Username**: admin  
**Password**: admin

## Using SQL Lab

### 1. Navigate to SQL Lab
- Click on "SQL" → "SQL Lab" in the top menu

### 2. Select Database
- In the "Database" dropdown, select **ClickHouse Telegraf**

### 3. Sample Queries

#### View Available Tables
```sql
SHOW TABLES FROM telegraf;
```

#### Check Table Schema
```sql
DESCRIBE TABLE telegraf.telegraf_metrics;
```

#### Count Metrics (if data has been imported)
```sql
SELECT count(*) FROM telegraf.telegraf_metrics;
```

#### Sample Metrics Data
```sql
SELECT * FROM telegraf.telegraf_metrics LIMIT 10;
```

## Importing Telegraf Data into ClickHouse

The Telegraf metrics are currently being written to a JSON Lines file. You have two options:

### Option 1: Manual Import (Testing)

Run this command to import the current metrics file:

```bash
# From the host
docker exec telegraf cat /tmp/clickhouse_metrics.jsonl | \
  docker exec -i clickhouse-server clickhouse-client \
  --query="INSERT INTO telegraf.telegraf_raw FORMAT JSONEachRow"
```

### Option 2: Automated Import Script

Create a script to periodically import data:

```bash
#!/bin/bash
# /home/netflow_agent/import_telegraf_to_clickhouse.sh

# Import Telegraf JSON data to ClickHouse
docker exec telegraf cat /tmp/clickhouse_metrics.jsonl | \
  docker exec -i clickhouse-server clickhouse-client \
  --query="INSERT INTO telegraf.telegraf_raw FORMAT JSONEachRow"

# Truncate the file after import (optional)
docker exec telegraf sh -c "> /tmp/clickhouse_metrics.jsonl"

echo "$(date): Imported Telegraf metrics to ClickHouse"
```

Then add to crontab to run every 5 minutes:
```bash
*/5 * * * * /home/netflow_agent/import_telegraf_to_clickhouse.sh >> /var/log/telegraf_import.log 2>&1
```

### Option 3: Real-time HTTP Insert (Production)

Update the Telegraf configuration to use direct HTTP inserts instead of file output.
See `/home/ciscootel/Cisco_OTEL_build/telemetry_collector/CLICKHOUSE_INTEGRATION.md` for details.

## Creating Visualizations in Superset

### 1. Create a Dataset

1. Go to **Data** → **Datasets**
2. Click **+ Dataset**
3. Select:
   - **Database**: ClickHouse Telegraf
   - **Schema**: telegraf
   - **Table**: telegraf_metrics (or telegraf_raw)
4. Click **Create Dataset and Create Chart**

### 2. Create Charts

Once you have a dataset, you can create various visualizations:

- **Time Series**: Monitor metrics over time
- **Table**: Display raw metric data
- **Big Number**: Show current values or totals
- **Pie Chart**: Distribution of metrics by tag
- **Bar Chart**: Compare metrics across devices

### Example Chart: Interface Traffic Over Time

1. **Chart Type**: Time Series Line Chart
2. **Time Column**: timestamp
3. **Metrics**: SUM(value) or AVG(value)
4. **Filters**: 
   - metric = 'native_ingress_rate'
   - tags.interface = 'eth1/1'

### 3. Create a Dashboard

1. Go to **Dashboards** → **+ Dashboard**
2. Add multiple charts to create a comprehensive view
3. Apply filters for interactive exploration

## Available Metrics

The Telegraf configuration collects various metrics from Cisco NXOS devices:

- **System Metrics**: CPU, Memory, Hostname
- **Interface Statistics**: Traffic rates, errors, discards
- **BGP Metrics**: Peers, routes, address families
- **Network Metrics**: MAC addresses, VLANs, CDP neighbors
- **Hardware**: Power supplies, temperature sensors

## Troubleshooting

### Cannot See ClickHouse Telegraf Database

1. Verify the database exists in Superset:
```bash
python3 /home/netflow_agent/setup_clickhouse_telegraf_connection.py
```

2. Check Superset logs:
```bash
docker logs superset --tail 50
```

### No Data in Tables

The metrics are being written to a file. You need to import them using one of the methods above.

Check if the file has data:
```bash
docker exec telegraf ls -lh /tmp/clickhouse_metrics.jsonl
docker exec telegraf wc -l /tmp/clickhouse_metrics.jsonl
```

### Connection Errors

Verify ClickHouse is accessible:
```bash
# From host
curl http://localhost:8123/
```

Verify from Superset container:
```bash
docker exec superset curl http://localhost:8123/
```

## Query Examples

### List All Measurements
```sql
SELECT DISTINCT name 
FROM telegraf.telegraf_raw 
ORDER BY name;
```

### Top Interfaces by Traffic
```sql
SELECT 
    JSONExtractString(tags, 'id') as interface,
    AVG(JSONExtractFloat(fields, 'octets')) as avg_octets
FROM telegraf.telegraf_raw
WHERE name = 'native_ingress_rate'
GROUP BY interface
ORDER BY avg_octets DESC
LIMIT 10;
```

### System CPU Usage Over Time
```sql
SELECT 
    timestamp,
    JSONExtractFloat(fields, 'used') as cpu_used
FROM telegraf.telegraf_raw
WHERE name = 'native_cpu_load'
ORDER BY timestamp DESC
LIMIT 100;
```

## Additional Resources

- ClickHouse Integration: `/home/ciscootel/Cisco_OTEL_build/telemetry_collector/CLICKHOUSE_INTEGRATION.md`
- Superset Documentation: https://superset.apache.org/docs/intro
- ClickHouse SQL Reference: https://clickhouse.com/docs/en/sql-reference/

## Related Files

- Superset Setup Script: `/home/netflow_agent/setup_clickhouse_telegraf_connection.py`
- Telegraf Config: `/home/ciscootel/Cisco_OTEL_build/telemetry_collector/etc/telegraf/telegraf.conf`
- ClickHouse Output: `/home/ciscootel/Cisco_OTEL_build/telemetry_collector/etc/telegraf/telegraf.d/clickhouse.conf`
