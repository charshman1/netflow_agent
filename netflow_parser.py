"""
NetFlow v9 Parser
Handles parsing of NetFlow version 9 packets including template management
"""

import struct
import logging
from typing import Dict, List, Tuple, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


# NetFlow v9 Field Types
FIELD_TYPES = {
    1: ('IN_BYTES', 'I'),
    2: ('IN_PKTS', 'I'),
    4: ('PROTOCOL', 'B'),
    5: ('SRC_TOS', 'B'),
    6: ('TCP_FLAGS', 'B'),
    7: ('L4_SRC_PORT', 'H'),
    8: ('IPV4_SRC_ADDR', '4s'),
    9: ('SRC_MASK', 'B'),
    10: ('INPUT_SNMP', 'H'),
    11: ('L4_DST_PORT', 'H'),
    12: ('IPV4_DST_ADDR', '4s'),
    13: ('DST_MASK', 'B'),
    14: ('OUTPUT_SNMP', 'H'),
    15: ('IPV4_NEXT_HOP', '4s'),
    16: ('SRC_AS', 'H'),
    17: ('DST_AS', 'H'),
    21: ('LAST_SWITCHED', 'I'),
    22: ('FIRST_SWITCHED', 'I'),
    27: ('IPV6_SRC_ADDR', '16s'),
    28: ('IPV6_DST_ADDR', '16s'),
    32: ('ICMP_TYPE', 'H'),
    56: ('IN_SRC_MAC', '6s'),
    57: ('OUT_DST_MAC', '6s'),
    60: ('IP_PROTOCOL_VERSION', 'B'),
    61: ('DIRECTION', 'B'),
    62: ('IPV6_NEXT_HOP', '16s'),
}


class NetFlowV9Parser:
    """Parser for NetFlow v9 packets"""
    
    def __init__(self):
        self.templates: Dict[Tuple[str, int, int], List[Tuple[str, int, str]]] = {}
        
    def parse_packet(self, data: bytes, source_ip: str) -> List[Dict]:
        """
        Parse a NetFlow v9 packet
        
        Args:
            data: Raw packet data
            source_ip: IP address of the exporter
            
        Returns:
            List of flow records
        """
        try:
            # Parse header (20 bytes)
            if len(data) < 20:
                logger.warning(f"Packet too short: {len(data)} bytes")
                return []
            
            header = struct.unpack('!HHIIIHH', data[:20])
            version = header[0]
            count = header[1]
            sys_uptime = header[2]
            unix_secs = header[3]
            sequence = header[4]
            source_id = header[5]
            
            if version != 9:
                logger.warning(f"Not a NetFlow v9 packet: version {version}")
                return []
            
            logger.debug(f"NetFlow v9 packet: count={count}, source_id={source_id}, seq={sequence}")
            
            flows = []
            offset = 20
            
            # Process flowsets (loop through all flowsets in packet, not just 'count' times)
            while offset + 4 <= len(data):
                if offset + 4 > len(data):
                    break
                    
                flowset_id, flowset_length = struct.unpack('!HH', data[offset:offset+4])
                
                if flowset_length < 4:
                    logger.warning(f"Invalid flowset length: {flowset_length}")
                    break
                
                flowset_data = data[offset:offset+flowset_length]
                
                if flowset_id == 0:
                    # Template flowset
                    logger.info(f"Received TEMPLATE flowset from {source_ip}, length={flowset_length}")
                    self._parse_template_flowset(flowset_data[4:], source_ip, source_id)
                elif flowset_id > 255:
                    # Data flowset
                    template_id = flowset_id
                    flow_records = self._parse_data_flowset(
                        flowset_data[4:], 
                        source_ip, 
                        source_id, 
                        template_id,
                        unix_secs,
                        sys_uptime
                    )
                    flows.extend(flow_records)
                else:
                    logger.debug(f"Skipping flowset ID {flowset_id}")
                
                offset += flowset_length
            
            return flows
            
        except Exception as e:
            logger.error(f"Error parsing NetFlow packet: {e}", exc_info=True)
            return []
    
    def _parse_template_flowset(self, data: bytes, source_ip: str, source_id: int):
        """Parse template flowset"""
        offset = 0
        
        while offset + 4 <= len(data):
            template_id, field_count = struct.unpack('!HH', data[offset:offset+4])
            offset += 4
            
            if template_id < 256:
                logger.warning(f"Invalid template ID: {template_id}")
                continue
            
            template = []
            for _ in range(field_count):
                if offset + 4 > len(data):
                    break
                    
                field_type, field_length = struct.unpack('!HH', data[offset:offset+4])
                offset += 4
                
                if field_type in FIELD_TYPES:
                    field_name, _ = FIELD_TYPES[field_type]
                    template.append((field_name, field_type, field_length))
                else:
                    # Unknown field type
                    template.append((f'UNKNOWN_{field_type}', field_type, field_length))
            
            template_key = (source_ip, source_id, template_id)
            self.templates[template_key] = template
            logger.info(f"Stored template {template_id} from {source_ip}:{source_id} with {field_count} fields")
    
    def _parse_data_flowset(self, data: bytes, source_ip: str, source_id: int, 
                           template_id: int, unix_secs: int, sys_uptime: int) -> List[Dict]:
        """Parse data flowset using stored template"""
        template_key = (source_ip, source_id, template_id)
        
        if template_key not in self.templates:
            logger.warning(f"Template {template_id} not found for {source_ip}:{source_id}")
            return []
        
        template = self.templates[template_key]
        record_length = sum(field[2] for field in template)
        
        if record_length == 0:
            return []
        
        flows = []
        offset = 0
        
        while offset + record_length <= len(data):
            flow = {
                'timestamp': datetime.utcfromtimestamp(unix_secs),
                'exporter_ip': source_ip,
                'source_id': source_id,
            }
            
            for field_name, field_type, field_length in template:
                field_data = data[offset:offset+field_length]
                offset += field_length
                
                try:
                    value = self._parse_field(field_type, field_data, field_length)
                    flow[field_name.lower()] = value
                except Exception as e:
                    logger.debug(f"Error parsing field {field_name}: {e}")
                    flow[field_name.lower()] = None
            
            flows.append(flow)
        
        return flows
    
    def _parse_field(self, field_type: int, data: bytes, length: int):
        """Parse individual field based on type"""
        if field_type in [8, 12, 15]:  # IPv4 addresses
            return '.'.join(str(b) for b in data)
        elif field_type in [27, 28, 62]:  # IPv6 addresses
            import socket
            return socket.inet_ntop(socket.AF_INET6, data)
        elif field_type in [56, 57]:  # MAC addresses
            return ':'.join(f'{b:02x}' for b in data)
        elif length == 1:
            return struct.unpack('!B', data)[0]
        elif length == 2:
            return struct.unpack('!H', data)[0]
        elif length == 4:
            return struct.unpack('!I', data)[0]
        elif length == 8:
            return struct.unpack('!Q', data)[0]
        else:
            return data.hex()
