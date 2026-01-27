#!/usr/bin/env python3
"""
Simple Kafka consumer to test NetFlow messages
Run this to verify NetFlow data is being published to Kafka
"""

from kafka import KafkaConsumer
import json
import sys

def main():
    print("Connecting to Kafka...")
    consumer = KafkaConsumer(
        'netflow',
        bootstrap_servers=['localhost:9092'],
        value_deserializer=lambda m: json.loads(m.decode('utf-8')),
        auto_offset_reset='latest',  # Start from latest messages
        group_id='netflow-test-consumer'
    )
    
    print("Listening for NetFlow messages on 'netflow' topic...")
    print("Press Ctrl+C to exit\n")
    
    message_count = 0
    try:
        for message in consumer:
            message_count += 1
            flow = message.value
            
            print(f"Message {message_count}:")
            print(f"  Partition: {message.partition}, Offset: {message.offset}")
            print(f"  Source: {flow.get('ipv4_src_addr')}:{flow.get('l4_src_port')}")
            print(f"  Dest: {flow.get('ipv4_dst_addr')}:{flow.get('l4_dst_port')}")
            print(f"  Protocol: {flow.get('protocol')}")
            print(f"  Bytes: {flow.get('in_bytes')}, Packets: {flow.get('in_pkts')}")
            
            if flow.get('src_country'):
                print(f"  Src Location: {flow.get('src_city', 'Unknown')}, {flow.get('src_country')}")
            if flow.get('dst_country'):
                print(f"  Dst Location: {flow.get('dst_city', 'Unknown')}, {flow.get('dst_country')}")
            
            print()
            
    except KeyboardInterrupt:
        print(f"\nReceived {message_count} messages")
        consumer.close()

if __name__ == '__main__':
    main()
