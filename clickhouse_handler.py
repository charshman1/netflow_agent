"""
ClickHouse Handler
Manages connection to ClickHouse and flow data insertion
"""

import logging
import clickhouse_connect
from typing import List, Dict
from datetime import datetime
import time

logger = logging.getLogger(__name__)


class ClickHouseHandler:
    """Handles ClickHouse database operations for NetFlow data"""
    
    def __init__(self, host: str, port: int, database: str, table: str, 
                 username: str = 'default', password: str = '', 
                 batch_size: int = 1000, flush_interval: int = 5):
        """
        Initialize ClickHouse connection
        
        Args:
            host: ClickHouse server host
            port: ClickHouse server port
            database: Database name
            table: Table name
            username: Username for authentication
            password: Password for authentication
            batch_size: Number of records to batch before insert
            flush_interval: Time in seconds before flushing batch
        """
        self.host = host
        self.port = port
        self.database = database
        self.table = table
        self.batch_size = batch_size
        self.flush_interval = flush_interval
        
        self.client = None
        self.buffer: List[Dict] = []
        self.last_flush = time.time()
        
        try:
            # Connect without specifying database first
            print(f"Connecting to ClickHouse {host}:{port}...")  # Debug
            self.client = clickhouse_connect.get_client(
                host=host,
                port=port,
                username=username,
                password=password
            )
            logger.info(f"Connected to ClickHouse at {host}:{port}")
            print("Creating database...")  # Debug
            self._create_database()
            print("Creating table...")  # Debug
            self._create_table()
            print("ClickHouse ready!")  # Debug
        except Exception as e:
            logger.error(f"Failed to connect to ClickHouse: {e}")
            raise
    
    def _create_database(self):
        """Create database if it doesn't exist"""
        try:
            self.client.command(f"CREATE DATABASE IF NOT EXISTS {self.database}")
            logger.info(f"Database {self.database} ready")
        except Exception as e:
            logger.error(f"Failed to create database: {e}")
            raise
    
    def _create_table(self):
        """Create flows table if it doesn't exist"""
        create_table_sql = f"""
        CREATE TABLE IF NOT EXISTS {self.database}.{self.table} (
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
        """
        
        try:
            self.client.command(create_table_sql)
            logger.info(f"Table {self.database}.{self.table} ready")
        except Exception as e:
            logger.error(f"Failed to create table: {e}")
            raise
    
    def add_flow(self, flow: Dict):
        """
        Add flow record to buffer
        
        Args:
            flow: Flow record dictionary
        """
        # Skip flows without valid IP addresses - these are likely metadata/options records
        src_ip = flow.get('ipv4_src_addr')
        dst_ip = flow.get('ipv4_dst_addr')
        
        if not src_ip or not dst_ip:
            logger.debug(f"Skipping flow without IP addresses")
            return
        
        # Skip 0.0.0.0 addresses (invalid/unset IPs)
        if src_ip == '0.0.0.0' or dst_ip == '0.0.0.0':
            logger.debug(f"Skipping flow with 0.0.0.0 address: {src_ip} -> {dst_ip}")
            return
        
        # Validate IPs are not ASCII-encoded strings (common parsing error)
        # Check if octets spell out ASCII words (indicates parser read wrong field type)
        try:
            src_octets = [int(x) for x in str(src_ip).split('.')]
            dst_octets = [int(x) for x in str(dst_ip).split('.')]
            
            # Must have exactly 4 octets
            if len(src_octets) != 4 or len(dst_octets) != 4:
                logger.debug(f"Skipping flow with invalid IP format: {src_ip} -> {dst_ip}")
                return
            
            # Count how many octets are zero - if 2+ are zero, likely corrupted
            src_zeros = sum(1 for o in src_octets if o == 0)
            dst_zeros = sum(1 for o in dst_octets if o == 0)
            if src_zeros >= 2 or dst_zeros >= 2:
                logger.debug(f"Skipping flow with suspicious zero octets: {src_ip} -> {dst_ip}")
                return
            
            # If 3+ octets are printable ASCII (>= 32 and <= 126), it's likely a string not an IP
            src_printable = sum(1 for o in src_octets if 32 <= o <= 126)
            dst_printable = sum(1 for o in dst_octets if 32 <= o <= 126)
            
            if src_printable >= 3 or dst_printable >= 3:
                logger.debug(f"Skipping flow with ASCII-like IPs: {src_ip} -> {dst_ip}")
                return
        except (ValueError, AttributeError):
            logger.debug(f"Skipping flow with invalid IP format: {src_ip} -> {dst_ip}")
            return
        
        # Ensure all required fields have default values (not None)
        defaults = {
            'l4_src_port': 0,
            'l4_dst_port': 0,
            'protocol': 0,
            'in_bytes': 0,
            'in_pkts': 0,
            'tcp_flags': 0,
            'src_tos': 0,
            'input_snmp': 0,
            'output_snmp': 0,
            'src_mask': 0,
            'dst_mask': 0,
            'src_as': 0,
            'dst_as': 0
        }
        
        # Apply defaults for None or missing values
        for key, default_value in defaults.items():
            if flow.get(key) is None:
                flow[key] = default_value
        
        self.buffer.append(flow)
        
        # Check if we should flush
        if len(self.buffer) >= self.batch_size:
            self.flush()
        elif time.time() - self.last_flush >= self.flush_interval:
            self.flush()
    
    def flush(self):
        """Flush buffered flows to ClickHouse"""
        if not self.buffer:
            return
        
        try:
            # CRITICAL: Clean all flows in buffer - replace ALL None values with defaults
            # This must happen before row construction to prevent ClickHouse serialization errors
            for flow in self.buffer:
                # Replace None with 0 for all numeric fields - check every time
                for field in ['l4_src_port', 'l4_dst_port', 'protocol', 'in_bytes', 'in_pkts',
                            'tcp_flags', 'src_tos', 'input_snmp', 'output_snmp', 'src_mask',
                            'dst_mask', 'src_as', 'dst_as', 'source_id', 'first_switched', 'last_switched']:
                    val = flow.get(field)
                    if val is None or val == '' or (isinstance(val, float) and val != val):  # None, empty string, or NaN
                        flow[field] = 0
                # Replace None with empty string for text fields  
                for field in ['ipv4_src_addr', 'ipv4_dst_addr', 'exporter_ip',
                            'src_country', 'src_city', 'dst_country', 'dst_city',
                            'src_asn_org', 'dst_asn_org']:
                    if flow.get(field) is None:
                        flow[field] = ''
                # Replace None with 0.0 for float fields
                for field in ['src_latitude', 'src_longitude', 'dst_latitude', 'dst_longitude']:
                    val = flow.get(field)
                    if val is None or (isinstance(val, float) and val != val):  # None or NaN
                        flow[field] = 0.0
                # Replace None with 0 for ASN fields (may come from GeoIP)
                for field in ['src_asn', 'dst_asn']:
                    val = flow.get(field)
                    if val is None:
                        flow[field] = 0
            
            # Prepare data for insertion
            columns = [
                'timestamp', 'exporter_ip', 'source_id',
                'ipv4_src_addr', 'ipv4_dst_addr', 'l4_src_port', 'l4_dst_port', 'protocol',
                'in_bytes', 'in_pkts', 'tcp_flags', 'src_tos',
                'input_snmp', 'output_snmp', 'src_mask', 'dst_mask',
                'src_as', 'dst_as', 'first_switched', 'last_switched',
                'src_country', 'src_city', 'src_latitude', 'src_longitude',
                'dst_country', 'dst_city', 'dst_latitude', 'dst_longitude',
                'src_asn', 'src_asn_org', 'dst_asn', 'dst_asn_org'
            ]
            
            data = []
            skipped = 0
            
            # Helper to safely convert to int - define once outside loop
            def safe_int(val, field_name='unknown'):
                if val is None:
                    return 0
                if isinstance(val, (int, float)):
                    # Check for NaN
                    if val != val:  # NaN check
                        return 0
                    return int(val)
                if isinstance(val, str):
                    if val.strip() == '':
                        return 0
                    try:
                        return int(val)
                    except (ValueError, TypeError):
                        logger.debug(f"Cannot convert '{val}' to int for {field_name}")
                        return 0
                try:
                    return int(val)
                except (ValueError, TypeError):
                    logger.debug(f"Cannot convert {type(val).__name__} value to int for {field_name}")
                    return 0
            
            for flow in self.buffer:
                try:
                    # Ensure ALL values are properly typed before creating row
                    # This prevents any None values from reaching ClickHouse serialization
                    row = [
                        flow.get('timestamp', datetime.utcnow()),
                        str(flow.get('exporter_ip') or ''),
                        int(safe_int(flow.get('source_id', 0), 'source_id')),
                        str(flow.get('ipv4_src_addr') or ''),
                        str(flow.get('ipv4_dst_addr') or ''),
                        int(safe_int(flow.get('l4_src_port', 0), 'l4_src_port')),
                        int(safe_int(flow.get('l4_dst_port', 0), 'l4_dst_port')),
                        int(safe_int(flow.get('protocol', 0), 'protocol')),
                        int(safe_int(flow.get('in_bytes', 0), 'in_bytes')),
                        int(safe_int(flow.get('in_pkts', 0), 'in_pkts')),
                        int(safe_int(flow.get('tcp_flags', 0), 'tcp_flags')),
                        int(safe_int(flow.get('src_tos', 0), 'src_tos')),
                        int(safe_int(flow.get('input_snmp', 0), 'input_snmp')),
                        int(safe_int(flow.get('output_snmp', 0), 'output_snmp')),
                        int(safe_int(flow.get('src_mask', 0), 'src_mask')),
                        int(safe_int(flow.get('dst_mask', 0), 'dst_mask')),
                        int(safe_int(flow.get('src_as', 0), 'src_as')),
                        int(safe_int(flow.get('dst_as', 0), 'dst_as')),
                        int(safe_int(flow.get('first_switched', 0), 'first_switched')),
                        int(safe_int(flow.get('last_switched', 0), 'last_switched')),
                        str(flow.get('src_country') or ''),
                        str(flow.get('src_city') or ''),
                        float(flow.get('src_latitude') or 0.0),
                        float(flow.get('src_longitude') or 0.0),
                        str(flow.get('dst_country') or ''),
                        str(flow.get('dst_city') or ''),
                        float(flow.get('dst_latitude') or 0.0),
                        float(flow.get('dst_longitude') or 0.0),
                        int(flow.get('src_asn') or 0),
                        str(flow.get('src_asn_org') or ''),
                        int(flow.get('dst_asn') or 0),
                        str(flow.get('dst_asn_org') or ''),
                    ]
                    data.append(row)
                except Exception as e:
                    logger.warning(f"Skipping invalid flow: {e}")
                    skipped += 1
                    continue
            
            if not data:
                logger.warning(f"No valid flows to insert (skipped {skipped})")
                self.buffer.clear()
                return
            
            # Try batch insert first
            try:
                self.client.insert(f"{self.database}.{self.table}", data, column_names=columns)
                logger.info(f"Inserted {len(data)} flow records into ClickHouse (skipped {skipped})")
                self.buffer.clear()
                self.last_flush = time.time()
            except Exception as batch_error:
                # Batch insert failed - try row by row to find and skip bad rows
                logger.warning(f"Batch insert failed: {batch_error}. Trying row-by-row insertion...")
                successful = 0
                failed = 0
                for i, row in enumerate(data):
                    try:
                        # Check for None values in row before inserting
                        for j, val in enumerate(row):
                            if val is None:
                                logger.error(f"Found None value in row {i}, column {columns[j]}: {row}")
                                raise ValueError(f"None value in column {columns[j]}")
                        
                        self.client.insert(f"{self.database}.{self.table}", [row], column_names=columns)
                        successful += 1
                    except Exception as row_error:
                        logger.error(f"Failed to insert row {i}: {row_error}")
                        logger.debug(f"Problematic row data: {row}")
                        failed += 1
                
                logger.info(f"Row-by-row insert: {successful} succeeded, {failed} failed")
                self.buffer.clear()
                self.last_flush = time.time()
            
        except Exception as e:
            logger.error(f"Critical error in flush: {e}")
            # Clear buffer to prevent continuous retry of bad data
            self.buffer.clear()
    
    def close(self):
        """Flush remaining data and close connection"""
        self.flush()
        if self.client:
            self.client.close()
            logger.info("ClickHouse connection closed")
