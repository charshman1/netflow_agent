#!/usr/bin/env python3
"""
NetFlow v9 Agent
Collects NetFlow v9 data, enriches with GeoIP/ASN, and stores in ClickHouse and/or Kafka
"""

import socket
import logging
import signal
import sys
import yaml
from pathlib import Path
from typing import Optional

from netflow_parser import NetFlowV9Parser
from geo_asn import GeoASNResolver
from clickhouse_handler import ClickHouseHandler
from kafka_handler import KafkaHandler


class NetFlowAgent:
    """Main NetFlow collection agent"""
    
    def __init__(self, config_path: str = 'config.yaml'):
        """
        Initialize NetFlow agent
        
        Args:
            config_path: Path to configuration file
        """
        self.running = False
        self.config = self._load_config(config_path)
        
        # Setup logging
        self._setup_logging()
        
        # Initialize components
        self.parser = NetFlowV9Parser()
        self.geo_resolver: Optional[GeoASNResolver] = None
        self.clickhouse: Optional[ClickHouseHandler] = None
        self.kafka: Optional[KafkaHandler] = None
        self.socket: Optional[socket.socket] = None
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _load_config(self, config_path: str) -> dict:
        """Load configuration from YAML file"""
        try:
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
            logging.info(f"Loaded configuration from {config_path}")
            return config
        except Exception as e:
            logging.error(f"Failed to load configuration: {e}")
            sys.exit(1)
    
    def _setup_logging(self):
        """Setup logging configuration"""
        log_config = self.config.get('logging', {})
        log_level = getattr(logging, log_config.get('level', 'INFO'))
        log_format = log_config.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        
        logging.basicConfig(
            level=log_level,
            format=log_format,
            handlers=[
                logging.StreamHandler(sys.stdout)
            ]
        )
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logging.info(f"Received signal {signum}, shutting down...")
        self.stop()
    
    def start(self):
        """Start the NetFlow agent"""
        print("Starting NetFlow v9 Agent...")  # Debug print
        logging.info("Starting NetFlow v9 Agent")
        
        # Initialize GeoIP/ASN resolver
        print("Initializing GeoIP resolver...")  # Debug
        geoip_config = self.config.get('geoip', {})
        if geoip_config.get('enabled', True):
            city_db = geoip_config.get('city_db')
            asn_db = geoip_config.get('asn_db')
            
            if city_db and Path(city_db).exists() or asn_db and Path(asn_db).exists():
                self.geo_resolver = GeoASNResolver(
                    city_db_path=city_db if Path(city_db).exists() else None,
                    asn_db_path=asn_db if Path(asn_db).exists() else None
                )
                logging.info("GeoIP/ASN enrichment enabled")
            else:
                logging.warning("GeoIP databases not found, enrichment disabled")
        
        # Initialize ClickHouse handler
        print("Initializing ClickHouse...")  # Debug
        ch_config = self.config.get('clickhouse', {})
        try:
            self.clickhouse = ClickHouseHandler(
                host=ch_config.get('host', 'localhost'),
                port=ch_config.get('port', 8123),
                database=ch_config.get('database', 'netflow'),
                table=ch_config.get('table', 'flows'),
                username=ch_config.get('username', 'default'),
                password=ch_config.get('password', ''),
                batch_size=ch_config.get('batch_size', 1000),
                flush_interval=ch_config.get('flush_interval', 5)
            )
            print("ClickHouse handler created!")  # Debug
        except Exception as e:
            logging.error(f"Failed to initialize ClickHouse: {e}")
            sys.exit(1)
        
        # Initialize Kafka handler (optional)
        kafka_config = self.config.get('kafka', {})
        if kafka_config.get('enabled', False):
            print("Initializing Kafka...")  # Debug
            try:
                self.kafka = KafkaHandler(
                    bootstrap_servers=kafka_config.get('bootstrap_servers', ['localhost:9092']),
                    topic=kafka_config.get('topic', 'netflow'),
                    batch_size=kafka_config.get('batch_size', 1000),
                    linger_ms=kafka_config.get('linger_ms', 100)
                )
                print("Kafka handler created!")  # Debug
                logging.info("Kafka output enabled")
            except Exception as e:
                logging.warning(f"Failed to initialize Kafka (continuing without it): {e}")
                self.kafka = None
        else:
            logging.info("Kafka output disabled")
        
        # Setup UDP socket
        print("Setting up UDP socket...")  # Debug
        nf_config = self.config.get('netflow', {})
        listen_host = nf_config.get('listen_host', '0.0.0.0')
        listen_port = nf_config.get('listen_port', 2055)
        buffer_size = nf_config.get('buffer_size', 65535)
        
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.bind((listen_host, listen_port))
            print(f"Listening on {listen_host}:{listen_port}")  # Debug
            logging.info(f"Listening for NetFlow v9 on {listen_host}:{listen_port}")
        except Exception as e:
            logging.error(f"Failed to bind socket: {e}")
            sys.exit(1)
        
        # Main collection loop
        self.running = True
        flows_received = 0
        
        try:
            while self.running:
                try:
                    data, addr = self.socket.recvfrom(buffer_size)
                    source_ip = addr[0]
                    
                    # Parse NetFlow packet
                    flows = self.parser.parse_packet(data, source_ip)
                    
                    if flows:
                        flows_received += len(flows)
                        print(f"Received {len(flows)} flows (total: {flows_received})")  # Debug
                        logging.debug(f"Received {len(flows)} flows from {source_ip}")
                        
                        # Enrich and store flows
                        for flow in flows:
                            # Enrich with GeoIP/ASN
                            if self.geo_resolver:
                                flow = self.geo_resolver.enrich_flow(flow)
                            
                            # Add to ClickHouse
                            if self.clickhouse:
                                self.clickhouse.add_flow(flow)
                            
                            # Add to Kafka (if enabled)
                            if self.kafka:
                                self.kafka.add_flow(flow)
                        
                        if flows_received % 1000 == 0:
                            logging.info(f"Processed {flows_received} flows")
                
                except socket.timeout:
                    continue
                except OSError as e:
                    if e.errno == 9:  # Bad file descriptor - socket was closed
                        break
                    logging.error(f"Socket error: {e}")
                    continue
                except Exception as e:
                    logging.error(f"Error processing packet: {e}", exc_info=True)
                    continue
        
        except KeyboardInterrupt:
            logging.info("Interrupted by user")
        finally:
            self.stop()
    
    def stop(self):
        """Stop the NetFlow agent"""
        if not self.running:
            return
        
        self.running = False
        logging.info("Stopping NetFlow agent...")
        
        # Close socket
        if self.socket:
            self.socket.close()
            logging.info("Socket closed")
        
        # Flush and close ClickHouse
        if self.clickhouse:
            self.clickhouse.close()
        
        # Flush and close Kafka
        if self.kafka:
            self.kafka.close()
        
        # Close GeoIP databases
        if self.geo_resolver:
            self.geo_resolver.close()
        
        logging.info("NetFlow agent stopped")


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='NetFlow v9 Agent')
    parser.add_argument(
        '-c', '--config',
        default='config.yaml',
        help='Path to configuration file (default: config.yaml)'
    )
    
    args = parser.parse_args()
    
    agent = NetFlowAgent(config_path=args.config)
    agent.start()


if __name__ == '__main__':
    main()
