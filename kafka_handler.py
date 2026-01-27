"""
Kafka Handler
Manages connection to Kafka and flow data publishing
"""

import logging
import json
from typing import Dict
from datetime import datetime
from kafka import KafkaProducer
from kafka.errors import KafkaError
import time

logger = logging.getLogger(__name__)


class KafkaHandler:
    """Handles Kafka producer operations for NetFlow data"""
    
    def __init__(self, bootstrap_servers: list, topic: str, 
                 batch_size: int = 1000, linger_ms: int = 100):
        """
        Initialize Kafka producer
        
        Args:
            bootstrap_servers: List of Kafka broker addresses
            topic: Kafka topic to publish to
            batch_size: Number of messages to batch before send
            linger_ms: Time to wait for batching (milliseconds)
        """
        self.topic = topic
        self.producer = None
        
        try:
            logger.info(f"Connecting to Kafka at {bootstrap_servers}")
            self.producer = KafkaProducer(
                bootstrap_servers=bootstrap_servers,
                value_serializer=lambda v: json.dumps(v, default=str).encode('utf-8'),
                batch_size=batch_size * 1024,  # Convert to bytes (rough estimate)
                linger_ms=linger_ms,
                acks=1,  # Wait for leader acknowledgment
                compression_type='gzip',
                retries=3
            )
            logger.info(f"Connected to Kafka, publishing to topic: {topic}")
        except Exception as e:
            logger.error(f"Failed to connect to Kafka: {e}")
            raise
    
    def add_flow(self, flow: Dict):
        """
        Publish flow record to Kafka
        
        Args:
            flow: Flow record dictionary
        """
        if not self.producer:
            logger.warning("Kafka producer not initialized, skipping flow")
            return
        
        # Skip flows without valid IP addresses
        src_ip = flow.get('ipv4_src_addr')
        dst_ip = flow.get('ipv4_dst_addr')
        
        if not src_ip or not dst_ip or src_ip == '0.0.0.0' or dst_ip == '0.0.0.0':
            return
        
        try:
            # Convert datetime objects to ISO format strings for JSON serialization
            flow_data = flow.copy()
            if 'timestamp' in flow_data and isinstance(flow_data['timestamp'], datetime):
                flow_data['timestamp'] = flow_data['timestamp'].isoformat()
            
            # Send to Kafka
            future = self.producer.send(self.topic, value=flow_data)
            
            # Optional: Add callback for debugging
            # future.add_callback(self._on_send_success)
            # future.add_errback(self._on_send_error)
            
        except Exception as e:
            logger.error(f"Failed to publish flow to Kafka: {e}")
    
    def _on_send_success(self, record_metadata):
        """Callback for successful send"""
        logger.debug(f"Message sent to {record_metadata.topic} partition {record_metadata.partition} offset {record_metadata.offset}")
    
    def _on_send_error(self, excp):
        """Callback for send error"""
        logger.error(f"Failed to send message to Kafka: {excp}")
    
    def flush(self):
        """Flush any pending messages"""
        if self.producer:
            try:
                self.producer.flush(timeout=10)
                logger.debug("Kafka producer flushed")
            except Exception as e:
                logger.error(f"Error flushing Kafka producer: {e}")
    
    def close(self):
        """Flush and close Kafka producer"""
        if self.producer:
            try:
                self.flush()
                self.producer.close(timeout=10)
                logger.info("Kafka producer closed")
            except Exception as e:
                logger.error(f"Error closing Kafka producer: {e}")
