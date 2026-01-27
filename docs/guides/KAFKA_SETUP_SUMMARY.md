# Kafka Integration - Setup Summary

## ✅ What Was Done

### 1. Kafka Installation
- Kafka installed in Docker at `/home/kafka`
- Running Kafka v7.5.0 with Zookeeper
- Accessible on `localhost:9092`

### 2. NetFlow Collector Updates
The following files were added/modified in `/home/netflow_agent`:

**New Files:**
- `kafka_handler.py` - Kafka producer implementation
- `test_kafka_consumer.py` - Test consumer for verification
- `KAFKA_INTEGRATION.md` - Comprehensive documentation

**Modified Files:**
- `main.py` - Updated to support dual output (ClickHouse + Kafka)
- `config.yaml` - Added Kafka configuration section

**Backup Files:**
- `main.py.backup` - Original collector code
- `config.yaml.backup` - Original configuration

### 3. Kafka Topic Created
- Topic name: `netflow`
- Partitions: 3
- Replication factor: 1

### 4. Python Dependencies
- `kafka-python` library installed in venv

## 🚀 Quick Start

### Check Kafka is Running
```bash
docker ps | grep kafka
```

### View NetFlow Configuration
```bash
cat /home/netflow_agent/config.yaml
```

### Restart NetFlow Collector (if running)
```bash
sudo systemctl restart netflow-agent
# or if running manually:
# cd /home/netflow_agent && source venv/bin/activate && python main.py
```

### Test Kafka Consumer
```bash
cd /home/netflow_agent
source venv/bin/activate
python test_kafka_consumer.py
```

### View Messages in Kafka
```bash
docker exec -it kafka kafka-console-consumer \
  --topic netflow \
  --bootstrap-server localhost:9093 \
  --from-beginning
```

## 📊 Data Flow

```
Router/Switch (NetFlow Exporter)
    ↓ UDP:2055
NetFlow Collector (/home/netflow_agent)
    ├→ ClickHouse (SQL queries, long-term storage)
    └→ Kafka (real-time streaming, integrations)
```

## 🔧 Configuration Options

Edit `/home/netflow_agent/config.yaml`:

```yaml
kafka:
  enabled: true                    # Enable/disable Kafka output
  bootstrap_servers:
    - "localhost:9092"             # Kafka broker address
  topic: "netflow"                 # Topic name
  batch_size: 1000                 # Batch size for performance
  linger_ms: 100                   # Batching delay in milliseconds
```

## ✅ Verification Checklist

- [ ] Kafka container is running
- [ ] `netflow` topic exists
- [ ] kafka-python library is installed
- [ ] config.yaml has Kafka section
- [ ] NetFlow collector has been restarted
- [ ] Test consumer receives messages

## 🎯 Use Cases Now Enabled

1. **Real-time Stream Processing**
   - Process NetFlow data with Spark, Flink, or Kafka Streams
   
2. **Multi-System Integration**
   - Same data can go to multiple destinations
   - ClickHouse for analytics, Kafka for streaming
   
3. **Event-Driven Applications**
   - Trigger alerts or actions based on flow patterns
   
4. **Data Pipeline Flexibility**
   - Forward to data lakes, SIEM systems, monitoring tools

## 📚 Documentation

- `/home/netflow_agent/KAFKA_INTEGRATION.md` - Full documentation
- `/home/kafka/README.md` - Kafka Docker setup guide

## 🔄 Rollback Instructions

To revert to original setup without Kafka:

```bash
cd /home/netflow_agent
cp main.py.backup main.py
cp config.yaml.backup config.yaml
sudo systemctl restart netflow-agent
```

## 🆘 Troubleshooting

### NetFlow collector won't start
```bash
cd /home/netflow_agent
source venv/bin/activate
python main.py  # Run in foreground to see errors
```

### No messages in Kafka
```bash
# Check topic exists
docker exec kafka kafka-topics --list --bootstrap-server localhost:9093

# Check NetFlow is receiving data
tail -f /home/netflow_agent/netflow-agent.log
```

### Kafka connection errors
```bash
# Verify Kafka is running
docker logs kafka

# Test connectivity
telnet localhost 9092
```

## 📞 Next Steps

1. Restart the NetFlow collector to enable Kafka output
2. Run the test consumer to verify data flow
3. Build your Kafka consumer applications
4. Integrate with stream processing frameworks

Enjoy your dual-output NetFlow collector! 🎉
