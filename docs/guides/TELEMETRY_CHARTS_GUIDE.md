# Telemetry Charts and Dashboards Guide

## Overview
Standard charts have been created in Apache Superset to visualize Cisco NXOS telemetry data streaming from Telegraf to ClickHouse.

## Access Information

**Superset URL:** http://localhost:8088  
**Username:** admin  
**Password:** admin  

## Created Resources

### Dashboard
- **Name:** Cisco Telemetry Dashboard
- **URL:** http://localhost:8088/superset/dashboard/1/
- **Contains:** 4 standard charts for network monitoring

### Datasets Created

1. **cpu_metrics**
   - Extracts CPU usage from native_cpu_load metrics
   - Fields: time, device, cpu_used
   
2. **memory_metrics**
   - Extracts memory usage from native_mem_usage metrics
   - Fields: time, device, mem_used, mem_total
   
3. **interface_traffic**
   - Extracts interface traffic rates
   - Fields: time, interface, bytes, rate_bps, direction
   - Includes both ingress and egress rates
   
4. **bgp_peers**
   - Extracts BGP peer statistics
   - Fields: time, device, established_peers, total_peers

### Charts Created

1. **CPU Usage Over Time**
   - Type: Time Series Line Chart
   - Shows CPU utilization trends by device
   - Time Range: Last hour
   
2. **Memory Usage**
   - Type: Time Series Bar Chart
   - Shows memory consumption by device
   - Time Range: Last hour
   
3. **Interface Traffic Rates**
   - Type: Time Series Line Chart
   - Shows bandwidth utilization per interface
   - Separate lines for ingress/egress
   - Time Range: Last 30 minutes
   
4. **BGP Peer Status**
   - Type: Big Number
   - Shows total established BGP peers
   - Time Range: Last 5 minutes

## Using the Dashboard

1. **Access the Dashboard:**
   ```bash
   Open browser: http://localhost:8088
   Login with admin/admin
   Navigate to: Dashboards → Cisco Telemetry Dashboard
   ```

2. **Refresh Data:**
   - Click the refresh icon in the dashboard toolbar
   - Data updates automatically from streaming ClickHouse source

3. **Customize Time Ranges:**
   - Click on any chart
   - Modify "Time Range" in the chart editor
   - Options: Last 5 minutes, 30 minutes, 1 hour, 1 day, etc.

4. **Filter Data:**
   - Use the filter bar at the top of the dashboard
   - Filter by device, interface, or other dimensions

## Creating Additional Charts

### Using SQL Lab

1. Go to **SQL Lab → SQL Editor**
2. Select database: **ClickHouse Telegraf**
3. Write custom queries using JSON extraction:

```sql
-- Example: Get all metric names
SELECT DISTINCT JSONExtractString(raw_json, 'name') as metric_name
FROM telegraf.metrics
LIMIT 100;

-- Example: Extract specific fields
SELECT 
    toDateTime(JSONExtractUInt(raw_json, 'timestamp')) as time,
    JSONExtractString(JSONExtractString(raw_json, 'tags'), 'source') as device,
    JSONExtractString(raw_json, 'name') as metric_name,
    raw_json
FROM telegraf.metrics
ORDER BY time DESC
LIMIT 10;
```

### Creating New Datasets

1. Go to **Data → Datasets**
2. Click **+ Dataset**
3. Select database: **ClickHouse Telegraf**
4. Choose "Virtual" and paste your SQL query
5. Save with a descriptive name

### Creating Charts from Datasets

1. Go to **Charts** → **+ Chart**
2. Select your dataset
3. Choose visualization type:
   - Time Series (Line/Bar/Area)
   - Table
   - Big Number
   - Pie Chart
   - World Map
   - And many more...
4. Configure metrics, dimensions, and filters
5. Save and add to dashboard

## Available Metrics

Based on your Cisco NXOS telemetry configuration, these metrics are available:

- `native_cpu_load` - CPU utilization
- `native_mem_usage` - Memory usage
- `native_ingress_rate` - Interface inbound traffic
- `native_egress_rate` - Interface outbound traffic
- `native_bgp_established_peers` - BGP established peers
- `native_bgp_configured_peers` - BGP configured peers

## ClickHouse JSON Extraction Functions

When working with the raw JSON data, use these ClickHouse functions:

```sql
-- Extract string value
JSONExtractString(raw_json, 'field_name')

-- Extract nested string
JSONExtractString(JSONExtractString(raw_json, 'tags'), 'tag_name')

-- Extract numeric values
JSONExtractFloat(JSONExtractString(raw_json, 'fields'), 'metric_name')
JSONExtractUInt(raw_json, 'timestamp')

-- Convert timestamp to datetime
toDateTime(JSONExtractUInt(raw_json, 'timestamp'))
```

## Automation Script

To recreate or add more charts, use the automation script:

```bash
cd /home/netflow_agent
python3 create_telemetry_charts.py
```

The script:
- Connects to Superset API
- Creates datasets from SQL queries
- Generates charts with predefined configurations
- Builds a dashboard with all charts

## Troubleshooting

### Charts Show No Data

1. **Verify data is streaming:**
   ```bash
   docker exec clickhouse-server clickhouse-client -q \
     "SELECT count() FROM telegraf.metrics WHERE \
     JSONExtractString(raw_json, 'name') = 'native_cpu_load'"
   ```

2. **Check time range:**
   - Ensure chart time range matches your data timeframe
   - Recent data: Use "Last 5 minutes" or "Last hour"

3. **Verify JSON extraction:**
   - Test queries in SQL Lab first
   - Check field names match your telemetry schema

### Dataset Errors

1. **Refresh dataset columns:**
   - Go to Data → Datasets
   - Find your dataset
   - Click "Edit" → "Sync columns from source"

2. **Re-run dataset query:**
   - Test the SQL in SQL Lab
   - Ensure it returns data before saving as dataset

### Connection Issues

1. **Check ClickHouse:**
   ```bash
   docker ps | grep clickhouse
   curl http://localhost:8123/ping
   ```

2. **Check Superset database connection:**
   - Go to Data → Databases
   - Click on "ClickHouse Telegraf"
   - Click "Test Connection"

## Performance Tips

1. **Use Materialized Views** (optional, for high-volume data):
   ```sql
   CREATE MATERIALIZED VIEW telegraf.cpu_metrics_mv
   ENGINE = MergeTree()
   ORDER BY (device, time)
   AS SELECT 
       toDateTime(JSONExtractUInt(raw_json, 'timestamp')) as time,
       JSONExtractString(JSONExtractString(raw_json, 'tags'), 'source') as device,
       JSONExtractFloat(JSONExtractString(raw_json, 'fields'), 'used') as cpu_used
   FROM telegraf.metrics
   WHERE JSONExtractString(raw_json, 'name') = 'native_cpu_load';
   ```

2. **Limit data retention:**
   - Add TTL to ClickHouse table to automatically delete old data
   - Example: Keep last 30 days

3. **Enable caching in Superset:**
   - Go to Settings → Database → Edit
   - Enable "Cache timeout" (3600 seconds = 1 hour)

## Next Steps

- **Add more metrics:** Extend datasets to include additional telemetry data
- **Create alerts:** Use Superset's alerting features for threshold notifications
- **Export reports:** Schedule email reports with chart snapshots
- **Embed dashboards:** Share dashboards via public URLs or embed in other tools

## Documentation

- [Apache Superset Documentation](https://superset.apache.org/docs/intro)
- [ClickHouse SQL Reference](https://clickhouse.com/docs/en/sql-reference/)
- [ClickHouse JSON Functions](https://clickhouse.com/docs/en/sql-reference/functions/json-functions)

---
**Created:** January 27, 2026  
**Script Location:** `/home/netflow_agent/create_telemetry_charts.py`  
**Dashboard ID:** 1
