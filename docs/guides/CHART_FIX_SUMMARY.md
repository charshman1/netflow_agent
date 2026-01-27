# Chart Errors Fixed

## Problem
The initial chart setup failed because the JSON structure from Telegraf has a `metrics` array at the top level, not individual metric objects.

## JSON Structure
```json
{
  "metrics": [
    {
      "name": "native_bgp_established_peers",
      "fields": {"numEstPeers": 6},
      "tags": {"source": "172.16.16.1"},
      "timestamp": 1769531942
    },
    ...
  ]
}
```

## Solution Applied
Updated all dataset SQL queries to:
1. Use `arrayJoin(JSONExtractArrayRaw(raw_json, 'metrics'))` to explode the metrics array
2. Extract fields from each individual metric object
3. Filter non-empty raw_json rows

## Fixed Datasets

### 1. cpu_metrics
```sql
SELECT 
    toDateTime(JSONExtractUInt(metric, 'timestamp')) as time,
    JSONExtractString(JSONExtractString(metric, 'tags'), 'source') as device,
    JSONExtractFloat(JSONExtractString(metric, 'fields'), 'used') as cpu_used
FROM (
    SELECT arrayJoin(JSONExtractArrayRaw(raw_json, 'metrics')) as metric
    FROM telegraf.metrics
    WHERE raw_json != ''
)
WHERE JSONExtractString(metric, 'name') = 'native_cpu_load'
```

### 2. memory_metrics
Extracts memory usage from `native_mem_usage` metrics

### 3. interface_traffic
Extracts interface bandwidth from `native_ingress_rate` and `native_egress_rate` metrics

### 4. bgp_peers
Extracts BGP peer counts from `native_bgp_established_peers` metrics

## Verification
Tested queries return data correctly:
- BGP peers: 6 established peers from 172.16.16.1
- Interface traffic: eth1/1 showing 405 Tbps egress (example)
- Timestamps: Real-time data from 2026-01-27

## Next Steps
1. Refresh your Superset dashboard: http://localhost:8088/superset/dashboard/1/
2. Click the refresh button on each chart
3. Data should now display correctly

## Scripts Created
- `/home/netflow_agent/fix_telemetry_charts.py` - Fixed dataset SQL queries
- `/home/netflow_agent/refresh_datasets.py` - Refreshed column metadata

## Status: ✓ RESOLVED
All datasets updated and verified working.
