# Configuration Guide

Comprehensive configuration guide for the NetFlow v9 Agent.

## Table of Contents

1. [Quick Start](#quick-start)
2. [Configuration File](#configuration-file)
3. [Network Configuration](#network-configuration)
4. [ClickHouse Configuration](#clickhouse-configuration)
5. [GeoIP Configuration](#geoip-configuration)
6. [Performance Tuning](#performance-tuning)
7. [Security Hardening](#security-hardening)
8. [Multi-Exporter Setup](#multi-exporter-setup)
9. [Integration Examples](#integration-examples)

---

## Quick Start

Minimal configuration to get started:

```bash
# 1. Edit config.yaml
cp config.yaml config.yaml.backup
nano config.yaml

# 2. Start agent
source venv/bin/activate
python main.py
```

---

## Configuration File

### Default config.yaml

```yaml
logging:
  level: INFO
  format: '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

netflow:
  listen_host: 0.0.0.0
  listen_port: 2055
  buffer_size: 65535

clickhouse:
  host: localhost
  port: 8123
  database: netflow
  table: flows
  username: default
  password: ''
  batch_size: 1000
  flush_interval: 5

geoip:
  enabled: true
  city_db: /usr/share/GeoIP/GeoLite2-City.mmdb
  asn_db: /usr/share/GeoIP/GeoLite2-ASN.mmdb
```

### Configuration Parameters Explained

#### Logging Section

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `level` | String | INFO | Log level: DEBUG, INFO, WARNING, ERROR, CRITICAL |
| `format` | String | Standard | Python logging format string |

**Examples:**

```yaml
# Detailed debugging
logging:
  level: DEBUG

# Production logging
logging:
  level: INFO

# Minimal logging
logging:
  level: WARNING
```

#### NetFlow Section

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `listen_host` | String | 0.0.0.0 | IP address to bind UDP socket |
| `listen_port` | Integer | 2055 | UDP port for NetFlow packets |
| `buffer_size` | Integer | 65535 | Maximum UDP packet size |

**Examples:**

```yaml
# Listen on specific interface
netflow:
  listen_host: 10.128.88.202
  listen_port: 2055
  buffer_size: 65535

# Use non-standard port
netflow:
  listen_host: 0.0.0.0
  listen_port: 9996
  buffer_size: 65535

# Larger buffer for jumbo frames
netflow:
  listen_host: 0.0.0.0
  listen_port: 2055
  buffer_size: 131072
```

#### ClickHouse Section

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `host` | String | localhost | ClickHouse server hostname/IP |
| `port` | Integer | 8123 | HTTP interface port |
| `database` | String | netflow | Database name |
| `table` | String | flows | Table name for flow records |
| `username` | String | default | ClickHouse username |
| `password` | String | '' | ClickHouse password |
| `batch_size` | Integer | 1000 | Records per batch insert |
| `flush_interval` | Integer | 5 | Seconds before forced flush |

**Examples:**

```yaml
# Remote ClickHouse server
clickhouse:
  host: clickhouse.example.com
  port: 8123
  database: netflow
  table: flows
  username: netflow_user
  password: 'secure_password_here'
  batch_size: 1000
  flush_interval: 5

# High-throughput configuration
clickhouse:
  host: localhost
  port: 8123
  database: netflow
  table: flows
  username: default
  password: ''
  batch_size: 5000    # Larger batches
  flush_interval: 10  # Less frequent flushes

# Low-latency configuration
clickhouse:
  host: localhost
  port: 8123
  database: netflow
  table: flows
  username: default
  password: ''
  batch_size: 100     # Smaller batches
  flush_interval: 1   # Frequent flushes
```

#### GeoIP Section

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `enabled` | Boolean | true | Enable GeoIP enrichment |
| `city_db` | String | Path | MaxMind City database path |
| `asn_db` | String | Path | MaxMind ASN database path |

**Examples:**

```yaml
# Full enrichment
geoip:
  enabled: true
  city_db: /usr/share/GeoIP/GeoLite2-City.mmdb
  asn_db: /usr/share/GeoIP/GeoLite2-ASN.mmdb

# Disable enrichment (better performance)
geoip:
  enabled: false

# Custom database locations
geoip:
  enabled: true
  city_db: /opt/maxmind/GeoLite2-City.mmdb
  asn_db: /opt/maxmind/GeoLite2-ASN.mmdb
```

---

## Network Configuration

### Firewall Rules

#### Linux iptables

```bash
# Allow NetFlow from specific exporter
sudo iptables -A INPUT -p udp -s 172.16.16.2 --dport 2055 -j ACCEPT

# Allow NetFlow from subnet
sudo iptables -A INPUT -p udp -s 172.16.0.0/16 --dport 2055 -j ACCEPT

# Save rules
sudo iptables-save | sudo tee /etc/iptables/rules.v4
```

#### Linux firewalld

```bash
# Open NetFlow port
sudo firewall-cmd --permanent --add-port=2055/udp
sudo firewall-cmd --reload

# Restrict to specific source
sudo firewall-cmd --permanent --add-rich-rule='
  rule family="ipv4" 
  source address="172.16.16.0/24" 
  port port="2055" protocol="udp" 
  accept'
sudo firewall-cmd --reload
```

### Network Interface Tuning

For high-volume NetFlow collection:

```bash
# Increase UDP receive buffer
sudo sysctl -w net.core.rmem_max=134217728
sudo sysctl -w net.core.rmem_default=134217728

# Make permanent
echo "net.core.rmem_max=134217728" | sudo tee -a /etc/sysctl.conf
echo "net.core.rmem_default=134217728" | sudo tee -a /etc/sysctl.conf
sudo sysctl -p
```

### Testing Connectivity

```bash
# Check if port is listening
sudo netstat -tulpn | grep 2055
sudo ss -ulpn | grep 2055

# Capture NetFlow packets
sudo tcpdump -i any -n udp port 2055 -c 10

# Capture to file for analysis
sudo tcpdump -i any -n udp port 2055 -w netflow.pcap
```

---

## ClickHouse Configuration

### Initial Setup

```bash
# Start ClickHouse with Docker
docker run -d \
  --name clickhouse-server \
  -p 8123:8123 \
  -p 9000:9000 \
  -e CLICKHOUSE_PASSWORD="" \
  -e CLICKHOUSE_DB=netflow \
  --ulimit nofile=262144:262144 \
  -v /var/lib/clickhouse:/var/lib/clickhouse \
  clickhouse/clickhouse-server:latest
```

### Authentication

#### Without Password (Development)

```yaml
clickhouse:
  username: default
  password: ''
```

#### With Password (Production)

```yaml
clickhouse:
  username: netflow_user
  password: 'your_secure_password'
```

Create user in ClickHouse:

```sql
CREATE USER netflow_user IDENTIFIED WITH plaintext_password BY 'your_secure_password';
GRANT SELECT, INSERT ON netflow.* TO netflow_user;
```

### Data Retention Policies

#### 1 Day Retention (Default)

```sql
ALTER TABLE netflow.flows 
MODIFY TTL timestamp + INTERVAL 1 DAY;
```

#### 7 Days Retention

```sql
ALTER TABLE netflow.flows 
MODIFY TTL timestamp + INTERVAL 7 DAY;
```

#### 30 Days Retention

```sql
ALTER TABLE netflow.flows 
MODIFY TTL timestamp + INTERVAL 30 DAY;
```

#### Tiered Retention (Detailed + Aggregated)

```sql
-- Keep detailed flows for 1 day
ALTER TABLE netflow.flows 
MODIFY TTL timestamp + INTERVAL 1 DAY;

-- Create aggregated table for long-term storage
CREATE TABLE netflow.flows_daily
ENGINE = MergeTree()
PARTITION BY toYYYYMM(day)
ORDER BY (day, ipv4_src_addr, ipv4_dst_addr)
TTL day + INTERVAL 90 DAY
AS SELECT
    toDate(timestamp) AS day,
    ipv4_src_addr,
    ipv4_dst_addr,
    protocol,
    l4_dst_port,
    count() AS flow_count,
    sum(in_bytes) AS total_bytes,
    sum(in_pkts) AS total_packets
FROM netflow.flows
GROUP BY day, ipv4_src_addr, ipv4_dst_addr, protocol, l4_dst_port;

-- Create materialized view for automatic aggregation
CREATE MATERIALIZED VIEW netflow.flows_daily_mv
TO netflow.flows_daily
AS SELECT
    toDate(timestamp) AS day,
    ipv4_src_addr,
    ipv4_dst_addr,
    protocol,
    l4_dst_port,
    count() AS flow_count,
    sum(in_bytes) AS total_bytes,
    sum(in_pkts) AS total_packets
FROM netflow.flows
GROUP BY day, ipv4_src_addr, ipv4_dst_addr, protocol, l4_dst_port;
```

### Performance Tuning

#### Memory Optimization

```bash
# In ClickHouse config (users.xml)
<max_memory_usage>10000000000</max_memory_usage>
<max_bytes_before_external_group_by>5000000000</max_bytes_before_external_group_by>
```

#### Compression

```sql
-- Check compression ratio
SELECT
    table,
    formatReadableSize(sum(data_compressed_bytes)) AS compressed,
    formatReadableSize(sum(data_uncompressed_bytes)) AS uncompressed,
    round(sum(data_uncompressed_bytes) / sum(data_compressed_bytes), 2) AS ratio
FROM system.parts
WHERE database = 'netflow' AND table = 'flows'
GROUP BY table;
```

---

## GeoIP Configuration

### Installing MaxMind Databases

#### Option 1: Manual Download

1. Sign up at https://www.maxmind.com/en/geolite2/signup
2. Download GeoLite2-City and GeoLite2-ASN (MMDB format)
3. Install databases:

```bash
sudo mkdir -p /usr/share/GeoIP
sudo cp GeoLite2-City.mmdb /usr/share/GeoIP/
sudo cp GeoLite2-ASN.mmdb /usr/share/GeoIP/
sudo chmod 644 /usr/share/GeoIP/*.mmdb
```

#### Option 2: Using geoipupdate (Automated)

```bash
# Install geoipupdate
sudo apt-get install geoipupdate

# Configure /etc/GeoIP.conf
AccountID YOUR_ACCOUNT_ID
LicenseKey YOUR_LICENSE_KEY
EditionIDs GeoLite2-City GeoLite2-ASN

# Update databases
sudo geoipupdate

# Add to cron for weekly updates
echo "0 2 * * 0 /usr/bin/geoipupdate" | sudo crontab -
```

### Verifying GeoIP Data

```bash
# Check database files
ls -lh /usr/share/GeoIP/

# Test GeoIP lookup
python3 << 'EOF'
import maxminddb

city_reader = maxminddb.open_database('/usr/share/GeoIP/GeoLite2-City.mmdb')
asn_reader = maxminddb.open_database('/usr/share/GeoIP/GeoLite2-ASN.mmdb')

# Test with Google DNS
test_ip = '8.8.8.8'
city_result = city_reader.get(test_ip)
asn_result = asn_reader.get(test_ip)

print(f"City: {city_result}")
print(f"ASN: {asn_result}")

city_reader.close()
asn_reader.close()
EOF
```

---

## Performance Tuning

### Low-Volume Configuration (<1000 flows/sec)

```yaml
clickhouse:
  batch_size: 500
  flush_interval: 5
```

### Medium-Volume Configuration (1000-10000 flows/sec)

```yaml
clickhouse:
  batch_size: 2000
  flush_interval: 3
```

### High-Volume Configuration (>10000 flows/sec)

```yaml
clickhouse:
  batch_size: 10000
  flush_interval: 10
```

### Memory-Constrained Environment

```yaml
clickhouse:
  batch_size: 100
  flush_interval: 1

geoip:
  enabled: false  # Disable enrichment to save memory
```

### Benchmarking

```bash
# Monitor memory usage
ps aux | grep python.*main.py

# Monitor CPU usage
top -p $(pgrep -f "python.*main.py")

# Check flow processing rate
watch -n 5 'tail -1 /tmp/agent.log'

# Monitor ClickHouse insertion rate
watch -n 5 'docker exec clickhouse-server clickhouse-client --password="" -q "SELECT count() FROM netflow.flows"'
```

---

## Security Hardening

### 1. Network Security

```bash
# Restrict UDP source IPs
sudo iptables -A INPUT -p udp --dport 2055 -s 172.16.16.2 -j ACCEPT
sudo iptables -A INPUT -p udp --dport 2055 -j DROP
```

### 2. ClickHouse Security

```sql
-- Create dedicated user with limited privileges
CREATE USER netflow_agent IDENTIFIED WITH plaintext_password BY 'StrongPassword123!';
GRANT SELECT, INSERT ON netflow.flows TO netflow_agent;

-- Restrict network access (in config.xml)
<listen_host>127.0.0.1</listen_host>
```

### 3. File Permissions

```bash
# Secure configuration file
chmod 600 /home/netflow_agent/config.yaml
chown netflow_user:netflow_user /home/netflow_agent/config.yaml

# Secure GeoIP databases
chmod 644 /usr/share/GeoIP/*.mmdb
```

### 4. Run as Non-Root User

```bash
# Create dedicated user
sudo useradd -r -s /bin/false netflow

# Grant capability to bind to port 2055
sudo setcap 'cap_net_bind_service=+ep' /home/netflow_agent/venv/bin/python3

# Run as netflow user
sudo -u netflow /home/netflow_agent/venv/bin/python /home/netflow_agent/main.py
```

---

## Multi-Exporter Setup

### Configuration for Multiple Sources

The agent automatically handles multiple exporters. Each flow is tagged with `exporter_ip` and `source_id`.

### Querying by Exporter

```sql
-- Flows by exporter
SELECT 
    exporter_ip,
    count() AS flows,
    sum(in_bytes) AS bytes
FROM netflow.flows
GROUP BY exporter_ip;

-- Specific exporter
SELECT * FROM netflow.flows 
WHERE exporter_ip = '172.16.16.2'
LIMIT 100;
```

### Per-Exporter Views

```sql
-- Create view for specific exporter
CREATE VIEW netflow.router1_flows AS
SELECT * FROM netflow.flows
WHERE exporter_ip = '172.16.16.2';

-- Create view for specific site
CREATE VIEW netflow.site_a_flows AS
SELECT * FROM netflow.flows
WHERE exporter_ip IN ('172.16.16.2', '172.16.16.3', '172.16.16.4');
```

---

## Integration Examples

### Grafana Dashboard

```sql
-- Time series query for Grafana
SELECT
    toStartOfInterval(timestamp, INTERVAL 60 SECOND) AS time,
    sum(in_bytes) * 8 / 60 AS bps
FROM netflow.flows
WHERE $__timeFilter(timestamp)
GROUP BY time
ORDER BY time;

-- Top sources query
SELECT
    ipv4_src_addr,
    sum(in_bytes) AS bytes
FROM netflow.flows
WHERE $__timeFilter(timestamp)
GROUP BY ipv4_src_addr
ORDER BY bytes DESC
LIMIT 10;
```

### Prometheus Exporter

Create a simple metrics endpoint:

```python
from prometheus_client import start_http_server, Gauge
import clickhouse_connect

flows_total = Gauge('netflow_flows_total', 'Total flows collected')
bytes_total = Gauge('netflow_bytes_total', 'Total bytes collected')

def collect_metrics():
    client = clickhouse_connect.get_client(host='localhost', password='')
    result = client.query('SELECT count(), sum(in_bytes) FROM netflow.flows')
    flows_total.set(result.result_rows[0][0])
    bytes_total.set(result.result_rows[0][1])

start_http_server(8000)
```

### Alerting

```sql
-- Detect DDoS attacks
SELECT
    ipv4_dst_addr,
    count() AS flow_count,
    sum(in_bytes) AS total_bytes
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 5 MINUTE
GROUP BY ipv4_dst_addr
HAVING flow_count > 10000
ORDER BY flow_count DESC;

-- Detect port scans
SELECT
    ipv4_src_addr,
    count(DISTINCT l4_dst_port) AS unique_ports,
    count(DISTINCT ipv4_dst_addr) AS unique_dests
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 5 MINUTE
GROUP BY ipv4_src_addr
HAVING unique_ports > 100
ORDER BY unique_ports DESC;
```

---

## Best Practices

1. **Start with default configuration** and tune based on actual traffic
2. **Monitor memory and CPU usage** during initial deployment
3. **Set appropriate TTL** based on storage capacity and retention requirements
4. **Keep GeoIP databases updated** for accurate geolocation
5. **Use batch processing** for high-volume environments
6. **Implement log rotation** for long-running deployments
7. **Test exporter configuration** before production deployment
8. **Document custom queries** and dashboard configurations
9. **Regular backups** of ClickHouse data (if long-term retention needed)
10. **Monitor ClickHouse disk usage** and set up alerts

---

## Troubleshooting Checklist

- [ ] Agent process is running
- [ ] UDP port 2055 is listening
- [ ] Firewall allows NetFlow traffic
- [ ] Exporter is configured correctly
- [ ] Templates are being received
- [ ] ClickHouse is accessible
- [ ] Database and table exist
- [ ] GeoIP databases are present (if enabled)
- [ ] Sufficient disk space available
- [ ] Network connectivity between components

---

For more information, see [README.md](README.md).
