# Quick Start Guide: Superset + ClickHouse + Telegraf

## What's Running

```
Cisco Devices (gNMI) → Telegraf → {InfluxDB, ClickHouse Export} → Superset Visualizations
                                           ↓
                                    ClickHouse Database
```

## Access Points

| Service | URL | Credentials |
|---------|-----|-------------|
| **Superset** | http://localhost:8088 | admin / admin |
| **ClickHouse HTTP** | http://localhost:8123 | default / (no password) |
| **ClickHouse Native** | localhost:9000 | default / (no password) |

## Quick Commands

### View Telegraf Metrics File
```bash
docker exec telegraf tail -f /tmp/clickhouse_metrics.jsonl
```

### Import Data to ClickHouse
```bash
docker exec telegraf cat /tmp/clickhouse_metrics.jsonl | \
  docker exec -i clickhouse-server clickhouse-client \
  --query="INSERT INTO telegraf.telegraf_raw FORMAT JSONEachRow"
```

### Query ClickHouse
```bash
docker exec clickhouse-server clickhouse-client -q "SHOW TABLES FROM telegraf"
docker exec clickhouse-server clickhouse-client -q "SELECT count(*) FROM telegraf.telegraf_metrics"
```

### Check Container Status
```bash
docker ps | grep -E "(superset|clickhouse|telegraf)"
```

### View Logs
```bash
docker logs telegraf --tail 50
docker logs clickhouse-server --tail 50
docker logs superset --tail 50
```

## Using Superset

1. **Access**: http://localhost:8088 (admin/admin)
2. **Go to SQL Lab**: SQL → SQL Lab
3. **Select Database**: "ClickHouse Telegraf"
4. **Run Query**:
   ```sql
   SHOW TABLES FROM telegraf;
   ```

## Next Steps

1. Import Telegraf data into ClickHouse (see commands above)
2. Create datasets in Superset from ClickHouse tables
3. Build visualizations and dashboards
4. Set up automated data import (cron job)

## Full Documentation

- `/home/netflow_agent/SUPERSET_CLICKHOUSE_TELEGRAF.md` - Complete guide
- `/home/ciscootel/Cisco_OTEL_build/telemetry_collector/CLICKHOUSE_INTEGRATION.md` - Integration details
