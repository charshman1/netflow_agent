#!/bin/bash
# NetFlow Agent Status Script

echo "=== NetFlow Agent Status ==="
echo ""

# Check if agent is running
AGENT_PID=$(ps aux | grep "python.*main.py" | grep -v grep | awk '{print $2}')
if [ -n "$AGENT_PID" ]; then
    echo "✓ Agent running (PID: $AGENT_PID)"
else
    echo "✗ Agent not running"
    exit 1
fi

echo ""
echo "=== Recent Activity ==="
tail -5 /tmp/agent.log 2>/dev/null || echo "No log file found"

echo ""
echo "=== ClickHouse Statistics ==="
docker exec clickhouse-server clickhouse-client --password '' -q "
SELECT 
    count() as total_flows,
    min(timestamp) as first_flow,
    max(timestamp) as latest_flow,
    count(DISTINCT exporter_ip) as exporters,
    count(DISTINCT ipv4_src_addr) as unique_src_ips,
    count(DISTINCT ipv4_dst_addr) as unique_dst_ips,
    sum(in_bytes) as total_bytes,
    sum(in_pkts) as total_packets
FROM netflow.flows
FORMAT Vertical"

echo ""
echo "=== Top Talkers (by bytes) ==="
docker exec clickhouse-server clickhouse-client --password '' -q "
SELECT 
    ipv4_src_addr,
    count() as flow_count,
    sum(in_bytes) as total_bytes,
    sum(in_pkts) as total_packets
FROM netflow.flows
GROUP BY ipv4_src_addr
ORDER BY total_bytes DESC
LIMIT 5"
