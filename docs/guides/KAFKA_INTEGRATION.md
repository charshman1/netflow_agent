# Kafka Integration for NetFlow Collector

The NetFlow collector now supports publishing flow data to Apache Kafka in addition to ClickHouse. This enables real-time stream processing, integration with other systems, and flexible data pipelines.

## Architecture

```
NetFlow Data → NetFlow Collector → ┬→ ClickHouse (SQL analytics)
                                    └→ Kafka (streaming/integration)
```

The collector publishes each enriched NetFlow record to both destinations simultaneously.

## Configuration

### 1. Enable Kafka in config.yaml

The Kafka integration is configured in `config.yaml`:

```yaml
kafka:
  enabled: true                    # Set to false to disable Kafka output
  bootstrap_servers:
    - "localhost:9092"             # Kafka broker addresses
  topic: "netflow"                 # Kafka topic name
  batch_size: 1000                 # Messages to batch before sending
  linger_ms: 100                   # Time to wait for batching (milliseconds)
```

### 2. Kafka Connection Details

- **Bootstrap Server**: `localhost:9092` (external connection)
- **Topic**: `netflow`
- **Partitions**: 3 (for parallel processing)
- **Message Format**: JSON with gzip compression
- **Serialization**: UTF-8 encoded JSON

## Message Format

Each NetFlow record is published as a JSON message:

```json
{
  "timestamp": "2026-01-26T16:30:45.123456",
  "exporter_ip": "192.168.1.1",
  "source_id": 0,
  "ipv4_src_addr": "10.0.1.15",
  "ipv4_dst_addr": "93.184.216.34",
  "l4_src_port": 54321,
  "l4_dst_port": 443,
  "protocol": 6,
  "in_bytes": 5432,
  "in_pkts": 12,
  "tcp_flags": 27,
  "src_tos": 0,
  "input_snmp": 1,
  "output_snmp": 2,
  "src_mask": 24,
  "dst_mask": 0,
  "src_as": 0,
  "dst_as": 15169,
  "first_switched": 1234567890,
  "last_switched": 1234567895,
  "src_country": "US",
  "src_city": "New York",
  "src_latitude": 40.7128,
  "src_longitude": -74.0060,
  "dst_country": "US",
  "dst_city": "San Francisco",
  "dst_latitude": 37.7749,
  "dst_longitude": -122.4194,
  "src_asn": 0,
  "src_asn_org": "",
  "dst_asn": 15169,
  "dst_asn_org": "Google LLC"
}
```

## Testing the Integration

### 1. Check Kafka Topic

```bash
# List all topics
docker exec kafka kafka-topics --list --bootstrap-server localhost:9093

# Describe netflow topic
docker exec kafka kafka-topics --describe --topic netflow --bootstrap-server localhost:9093
```

### 2. Test Consumer

Use the provided test consumer to verify messages are being published:

```bash
cd /home/netflow_agent
source venv/bin/activate
python test_kafka_consumer.py
```

This will display incoming NetFlow messages in real-time. Press Ctrl+C to exit.

### 3. Command-Line Consumer

You can also use Kafka's built-in console consumer:

```bash
# View messages from beginning
docker exec -it kafka kafka-console-consumer \
  --topic netflow \
  --bootstrap-server localhost:9093 \
  --from-beginning

# View latest messages
docker exec -it kafka kafka-console-consumer \
  --topic netflow \
  --bootstrap-server localhost:9093
```

## Consuming NetFlow Data from Kafka

### Python Consumer Example

```python
from kafka import KafkaConsumer
import json

consumer = KafkaConsumer(
    'netflow',
    bootstrap_servers=['localhost:9092'],
    value_deserializer=lambda m: json.loads(m.decode('utf-8')),
    group_id='my-consumer-group'
)

for message in consumer:
    flow = message.value
    # Process flow data
    print(f"{flow['ipv4_src_addr']} -> {flow['ipv4_dst_addr']}")
```

### Java Consumer Example

```java
Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("group.id", "netflow-consumer");
props.put("key.deserializer", "org.apache.kafka.common.serialization.StringDeserializer");
props.put("value.deserializer", "org.apache.kafka.common.serialization.StringDeserializer");

KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
consumer.subscribe(Collections.singletonList("netflow"));

while (true) {
    ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(100));
    for (ConsumerRecord<String, String> record : records) {
        JsonObject flow = JsonParser.parseString(record.value()).getAsJsonObject();
        // Process flow data
    }
}
```

## Use Cases

### 1. Real-Time Anomaly Detection

Stream NetFlow data to a real-time processing framework like Apache Flink or Spark Streaming for immediate threat detection.

### 2. Data Lake Integration

Forward NetFlow data to data lake platforms (S3, HDFS) using Kafka Connect.

### 3. Multiple Consumers

Different applications can consume the same NetFlow stream:
- Security monitoring tools
- Capacity planning systems
- Billing/accounting systems
- Network visualization dashboards

### 4. Event-Driven Architecture

Trigger actions based on NetFlow patterns:
- Alert on suspicious traffic
- Auto-scale network resources
- Block malicious IPs

## Performance Considerations

### Batching

The collector batches messages before sending to Kafka for efficiency:
- `batch_size`: Number of messages to batch (default: 1000)
- `linger_ms`: Time to wait for batching (default: 100ms)

### Compression

Messages are compressed using gzip to reduce network bandwidth and storage.

### Partitioning

The `netflow` topic has 3 partitions for parallel processing. Kafka automatically distributes messages across partitions.

### Reliability

- `acks=1`: Wait for leader acknowledgment (balanced reliability/performance)
- `retries=3`: Retry failed sends up to 3 times

## Monitoring

### Check Consumer Lag

```bash
docker exec kafka kafka-consumer-groups \
  --bootstrap-server localhost:9093 \
  --describe --group <consumer-group-name>
```

### View Topic Offsets

```bash
docker exec kafka kafka-run-class kafka.tools.GetOffsetShell \
  --broker-list localhost:9093 \
  --topic netflow
```

## Troubleshooting

### Kafka Connection Failed

If the collector can't connect to Kafka:

1. Verify Kafka is running:
   ```bash
   docker ps | grep kafka
   ```

2. Check Kafka logs:
   ```bash
   docker logs kafka
   ```

3. Test connectivity:
   ```bash
   telnet localhost 9092
   ```

### No Messages Appearing

1. Verify Kafka is enabled in `config.yaml`
2. Check collector logs for errors
3. Verify NetFlow data is being received
4. Check topic exists:
   ```bash
   docker exec kafka kafka-topics --list --bootstrap-server localhost:9093
   ```

### Consumer Lag Growing

If consumers can't keep up:

1. Increase number of consumer instances
2. Ensure consumers are in the same consumer group
3. Add more partitions to the topic
4. Optimize consumer processing logic

## Disabling Kafka Output

To disable Kafka and only use ClickHouse:

```yaml
kafka:
  enabled: false
```

Restart the NetFlow collector after changing the configuration.

## Integration with Other Systems

### Kafka Connect

Use Kafka Connect to integrate with:
- Elasticsearch
- MongoDB
- PostgreSQL
- S3
- HDFS
- And many more...

### Stream Processing

Process NetFlow streams with:
- Apache Flink
- Apache Spark Streaming
- Kafka Streams
- Apache Storm

### Example: Kafka to Elasticsearch

```bash
# Using Kafka Connect Elasticsearch Sink
docker run -d \
  --name=kafka-connect \
  --network=kafka_default \
  -e CONNECT_BOOTSTRAP_SERVERS=kafka:9093 \
  -e CONNECT_GROUP_ID=netflow-connect \
  confluentinc/cp-kafka-connect:latest
```

## Security Considerations

For production deployments:

1. **Enable TLS/SSL** for encrypted communication
2. **Configure SASL** for authentication
3. **Use ACLs** to control topic access
4. **Enable encryption at rest** for Kafka logs
5. **Network segmentation** - isolate Kafka brokers

## Backup Files

Original files have been backed up:
- `main.py.backup` - Original collector code
- `config.yaml.backup` - Original configuration

To revert to the original setup, restore these files.
