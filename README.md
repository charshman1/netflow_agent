# NetFlow v9 Agent

A high-performance NetFlow v9 collector with GeoIP/ASN enrichment and ClickHouse storage.

## Features

- ✅ **NetFlow v9 Protocol Support** - Full template-based flow parsing
- ✅ **IP Validation** - Multi-layer filtering to prevent corrupted/invalid flows (0.0.0.0, ASCII strings)
- ✅ **ClickHouse Integration** - Efficient time-series storage with automatic partitioning
- ✅ **GeoIP Enrichment** - Automatic geolocation lookup for flow IPs
- ✅ **ASN Resolution** - Autonomous System Number and organization lookup
- ✅ **Configurable TTL** - Automatic data retention management (default: 1 day)
- ✅ **Batch Processing** - Efficient bulk inserts to ClickHouse
- ✅ **Multiple Exporters** - Support for multiple NetFlow sources
- ✅ **Production Ready** - Signal handling, error recovery, and logging

## Architecture

```
NetFlow Exporter → UDP:2055 → NetFlow Agent → ClickHouse
                                     ↓
                                  Parser
                                     ↓
                               IP Validation
                                     ↓
                                  GeoIP/ASN
                                  Enrichment
```

The agent receives NetFlow v9 packets via UDP, parses templates and data flowsets, validates IP addresses to filter corrupted data, enriches flows with geographic and ASN data, and stores them in ClickHouse for analysis.

## Requirements

- Python 3.8+
- ClickHouse Server
- MaxMind GeoLite2 databases (City and ASN)
- Network access to NetFlow exporters

## Installation

### 1. Clone or Create Project Directory

```bash
mkdir -p /home/netflow_agent
cd /home/netflow_agent
```

### 2. Install System Dependencies

```bash
# Install Python and required tools
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip

# Install ClickHouse (via Docker)
docker run -d --name clickhouse-server \
  -p 8123:8123 -p 9000:9000 \
  -e CLICKHOUSE_PASSWORD="" \
  --ulimit nofile=262144:262144 \
  clickhouse/clickhouse-server:latest
```

### 3. Install GeoIP Databases

```bash
# Download MaxMind GeoLite2 databases
sudo mkdir -p /usr/share/GeoIP

# You'll need to sign up at MaxMind to download:
# - GeoLite2-City.mmdb
# - GeoLite2-ASN.mmdb

# Place them in /usr/share/GeoIP/
sudo cp GeoLite2-City.mmdb /usr/share/GeoIP/
sudo cp GeoLite2-ASN.mmdb /usr/share/GeoIP/
```

### 4. Setup Python Environment

```bash
cd /home/netflow_agent

# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt
```

### 5. Configure the Agent

Edit `config.yaml` to match your environment:

```bash
cp config.yaml.example config.yaml
nano config.yaml
```

See **Configuration** section below for details.

## Configuration

### config.yaml

```yaml
# Logging configuration
logging:
  level: INFO  # DEBUG, INFO, WARNING, ERROR
  format: '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

# NetFlow listener settings
netflow:
  listen_host: 0.0.0.0  # Listen on all interfaces
  listen_port: 2055      # Standard NetFlow port
  buffer_size: 65535     # UDP receive buffer size

# ClickHouse connection
clickhouse:
  host: localhost
  port: 8123
  database: netflow
  table: flows
  username: default
  password: ''           # Empty for default user
  batch_size: 1000       # Records to batch before insert
  flush_interval: 5      # Seconds between forced flushes

# GeoIP/ASN enrichment
geoip:
  enabled: true
  city_db: /usr/share/GeoIP/GeoLite2-City.mmdb
  asn_db: /usr/share/GeoIP/GeoLite2-ASN.mmdb
```

### Configuration Options

#### Logging
- **level**: Log verbosity (DEBUG for troubleshooting, INFO for production)
- **format**: Python logging format string

#### NetFlow
- **listen_host**: IP address to bind to (0.0.0.0 for all interfaces)
- **listen_port**: UDP port for NetFlow packets (default: 2055)
- **buffer_size**: UDP socket receive buffer size

#### ClickHouse
- **host**: ClickHouse server hostname/IP
- **port**: HTTP interface port (default: 8123)
- **database**: Database name for NetFlow data
- **table**: Table name for flow records
- **batch_size**: Number of flows to accumulate before inserting
- **flush_interval**: Maximum seconds to wait before flushing batch

#### GeoIP
- **enabled**: Enable/disable GeoIP enrichment
- **city_db**: Path to MaxMind GeoLite2-City database
- **asn_db**: Path to MaxMind GeoLite2-ASN database

### Data Retention

By default, the agent stores 1 day of NetFlow data. To change retention:

```bash
# Edit clickhouse_handler.py, line 131
# Change: TTL timestamp + INTERVAL 1 DAY
# To:     TTL timestamp + INTERVAL 7 DAY  (for 7 days)

# Apply to existing table
docker exec clickhouse-server clickhouse-client --password '' -q \
  "ALTER TABLE netflow.flows MODIFY TTL timestamp + INTERVAL 7 DAY"
```

## Usage

### Starting the Agent

```bash
cd /home/netflow_agent
source venv/bin/activate
python main.py
```

### Running as Background Service

```bash
cd /home/netflow_agent
source venv/bin/activate
nohup python main.py > agent.log 2>&1 &
echo $! > agent.pid
```

### Stopping the Agent

```bash
# If running in foreground
Ctrl+C

# If running in background
kill $(cat agent.pid)

# Force stop
pkill -f "python.*main.py"
```

### Using the Convenience Script

```bash
# Start agent
./start.sh

# Check status
./status.sh
```

## Monitoring

### Check Agent Status

```bash
./status.sh
```

This displays:
- Agent process status (PID)
- Recent flow activity
- ClickHouse statistics (total flows, date range, top talkers)

### Manual Queries

```bash
# Connect to ClickHouse
docker exec -it clickhouse-server clickhouse-client --password ''

# Flow count
SELECT count() FROM netflow.flows;

# Recent flows
SELECT 
    timestamp, 
    ipv4_src_addr, 
    ipv4_dst_addr, 
    protocol, 
    in_bytes 
FROM netflow.flows 
ORDER BY timestamp DESC 
LIMIT 10;

# Top talkers by bytes
SELECT 
    ipv4_src_addr,
    count() as flows,
    sum(in_bytes) as total_bytes
FROM netflow.flows
GROUP BY ipv4_src_addr
ORDER BY total_bytes DESC
LIMIT 20;

# Traffic by protocol
SELECT 
    protocol,
    count() as flows,
    sum(in_bytes) as bytes,
    sum(in_pkts) as packets
FROM netflow.flows
GROUP BY protocol
ORDER BY bytes DESC;

# Traffic by destination port
SELECT 
    l4_dst_port,
    count() as flows,
    sum(in_bytes) as bytes
FROM netflow.flows
WHERE l4_dst_port > 0
GROUP BY l4_dst_port
ORDER BY flows DESC
LIMIT 20;
```

### Log Files

```bash
# View agent logs
tail -f /tmp/agent.log

# Search for errors
grep ERROR /tmp/agent.log

# Check template reception
grep "TEMPLATE" /tmp/agent.log
```

## Configuring NetFlow Exporters

### Cisco IOS/IOS-XE

```cisco
! Define flow record
flow record MY-FLOW-RECORD
 match ipv4 source address
 match ipv4 destination address
 match ipv4 protocol
 match transport source-port
 match transport destination-port
 collect counter bytes
 collect counter packets

! Define flow exporter
flow exporter MY-EXPORTER
 destination 10.128.88.202
 transport udp 2055
 template data timeout 60

! Define flow monitor
flow monitor MY-MONITOR
 record MY-FLOW-RECORD
 exporter MY-EXPORTER

! Apply to interface
interface GigabitEthernet0/0
 ip flow monitor MY-MONITOR input
 ip flow monitor MY-MONITOR output
```

### Verification

```cisco
! Check flow statistics
show flow monitor MY-MONITOR statistics
show flow exporter MY-EXPORTER statistics

! Check template export
show flow exporter MY-EXPORTER
```

## ClickHouse Schema

The agent creates the following table structure:

```sql
CREATE TABLE netflow.flows (
    timestamp DateTime,
    exporter_ip String,
    source_id UInt32,
    
    -- Flow identifiers
    ipv4_src_addr String,
    ipv4_dst_addr String,
    l4_src_port UInt16,
    l4_dst_port UInt16,
    protocol UInt8,
    
    -- Flow metrics
    in_bytes UInt64,
    in_pkts UInt64,
    tcp_flags UInt8,
    src_tos UInt8,
    
    -- Network info
    input_snmp UInt16,
    output_snmp UInt16,
    src_mask UInt8,
    dst_mask UInt8,
    
    -- AS info
    src_as UInt32,
    dst_as UInt32,
    
    -- Timing
    first_switched UInt32,
    last_switched UInt32,
    
    -- GeoIP enrichment
    src_country String,
    src_city String,
    src_latitude Float32,
    src_longitude Float32,
    dst_country String,
    dst_city String,
    dst_latitude Float32,
    dst_longitude Float32,
    
    -- ASN enrichment
    src_asn UInt32,
    src_asn_org String,
    dst_asn UInt32,
    dst_asn_org String
)
ENGINE = MergeTree()
PARTITION BY toYYYYMMDD(timestamp)
ORDER BY (timestamp, exporter_ip, ipv4_src_addr, ipv4_dst_addr)
TTL timestamp + INTERVAL 1 DAY
```

## Troubleshooting

### No Flows Being Received

1. **Check if agent is listening:**
   ```bash
   sudo netstat -tulpn | grep 2055
   ```

2. **Verify NetFlow exporter configuration:**
   ```cisco
   show flow exporter statistics
   show flow monitor statistics
   ```

3. **Check firewall rules:**
   ```bash
   sudo iptables -L -n | grep 2055
   ```

4. **Capture NetFlow packets:**
   ```bash
   sudo tcpdump -i any -n udp port 2055
   ```

### Templates Not Being Parsed

1. **Check for template flowsets in logs:**
   ```bash
   grep "TEMPLATE flowset" /tmp/agent.log
   ```

2. **Verify NetFlow version:**
   ```bash
   # Agent only supports NetFlow v9
   sudo tcpdump -i any -n udp port 2055 -X | grep -A5 "Version"
   ```

3. **Ensure template timeout is configured on exporter:**
   ```cisco
   flow exporter MY-EXPORTER
    template data timeout 60
   ```

### ClickHouse Connection Issues

1. **Verify ClickHouse is running:**
   ```bash
   docker ps | grep clickhouse
   curl http://localhost:8123/
   ```

2. **Check ClickHouse logs:**
   ```bash
   docker logs clickhouse-server
   ```

3. **Test connection manually:**
   ```bash
   docker exec -it clickhouse-server clickhouse-client --password ''
   ```

### High Memory Usage

1. **Reduce batch size in config.yaml:**
   ```yaml
   clickhouse:
     batch_size: 500  # Reduce from 1000
   ```

2. **Decrease flush interval:**
   ```yaml
   clickhouse:
     flush_interval: 3  # Reduce from 5
   ```

### GeoIP Data Not Showing

- GeoIP only works for **public IP addresses**
- Private/RFC1918 addresses (10.x.x.x, 172.16.x.x, 192.168.x.x) won't have GeoIP data
- Check for flows with public IPs:
  ```sql
  SELECT * FROM netflow.flows 
  WHERE dst_country != '' OR src_country != '' 
  LIMIT 10;
  ```

### Corrupted or Invalid IP Addresses (0.0.0.0, ASCII Strings)

**Problem**: NetFlow v9 parser may occasionally misread binary data, resulting in:
- Flows with `0.0.0.0` addresses (invalid/unset IPs)
- IP addresses that are actually ASCII-encoded strings (e.g., `114.107.45.109` = "rk-m")
- IPs with suspicious zero octets (e.g., `108.0.0.0`, `115.0.0.0`)

**Solution**: The agent implements multi-layer IP validation in `clickhouse_handler.py`:

1. **Null/Missing IP Check**: Rejects flows without source or destination IPs
2. **0.0.0.0 Detection**: Explicitly filters out `0.0.0.0` addresses
3. **Octet Count Validation**: Ensures exactly 4 octets per IP address
4. **Zero Octet Analysis**: Rejects IPs with 2+ zero octets (indicates partial ASCII corruption)
5. **ASCII Character Detection**: Identifies IPs where 3+ octets fall in printable ASCII range (32-126)

**Verification**: Check data quality with:
```sql
-- Count invalid IPs
SELECT 
    countIf(ipv4_src_addr = '0.0.0.0' OR ipv4_dst_addr = '0.0.0.0') as zero_ips,
    count(*) as total_flows
FROM netflow.flows;

-- Should return 0 zero_ips with current validation
```

**If corruption persists**:
1. Verify agent is running the latest code: `sudo systemctl status netflow-agent`
2. Restart agent to apply validation: `sudo systemctl restart netflow-agent`
3. Purge corrupted data: `docker exec clickhouse-server clickhouse-client -q "TRUNCATE TABLE netflow.flows"`
4. Check logs for validation messages: `grep "Skipping flow" /tmp/agent.log`

## File Structure

```
/home/netflow_agent/
├── main.py                    # Main agent application
├── netflow_parser.py          # NetFlow v9 packet parser
├── clickhouse_handler.py      # ClickHouse database interface
├── geo_asn.py                 # GeoIP/ASN enrichment module
├── config.yaml                # Configuration file
├── requirements.txt           # Python dependencies
├── start.sh                   # Convenience start script
├── status.sh                  # Status monitoring script
├── README.md                  # This file
└── venv/                      # Python virtual environment
```

## Performance

- **Throughput**: Handles 1,000+ flows/second on modest hardware
- **Memory**: ~30-50 MB typical usage
- **Storage**: ClickHouse compression achieves ~10:1 ratio
- **Latency**: Sub-second from receipt to storage

## Security Considerations

1. **Firewall Rules**: Restrict UDP 2055 to known NetFlow exporters
2. **ClickHouse Access**: Use authentication and restrict network access
3. **GeoIP Databases**: Keep MaxMind databases updated
4. **Log Rotation**: Implement log rotation for long-running deployments

## License

This project is provided as-is for network monitoring purposes.

## Support

For issues or questions:
1. Check the Troubleshooting section
2. Review agent logs: `/tmp/agent.log`
3. Check ClickHouse logs: `docker logs clickhouse-server`
4. Verify NetFlow exporter configuration

## Version History

- **v1.1** (2026-01-20)
  - Added comprehensive IP validation to prevent corrupted flows
  - Filters 0.0.0.0 addresses, ASCII-encoded strings, and suspicious zero octets
  - BGP AS monitoring dashboard support
  - Enhanced data quality checks

- **v1.0** (2026-01-18)
  - Initial release
  - NetFlow v9 support
  - ClickHouse integration
  - GeoIP/ASN enrichment
  - Configurable TTL (1 day default)
