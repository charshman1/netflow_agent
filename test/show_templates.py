#!/usr/bin/env python3
"""Show template details"""

import struct
import logging
from netflow_parser import NetFlowV9Parser, FIELD_TYPES

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

parser = NetFlowV9Parser()

# Read pcap file and parse first template packet
with open('/tmp/netflow_debug.pcap', 'rb') as f:
    pcap_header = f.read(24)
    
    packet_count = 0
    
    while packet_count < 5:
        pkt_header = f.read(16)
        if len(pkt_header) < 16:
            break
        
        ts_sec, ts_usec, incl_len, orig_len = struct.unpack('IIII', pkt_header)
        pkt_data = f.read(incl_len)
        
        # Find NetFlow data
        for offset in range(40, 60):
            if len(pkt_data) >= offset + 20:
                try:
                    version = struct.unpack('!H', pkt_data[offset:offset+2])[0]
                    if version == 9:
                        nf_data = pkt_data[offset:]
                        flows = parser.parse_packet(nf_data, "172.16.16.2")
                        break
                except:
                    pass
        
        packet_count += 1

print("\n=== TEMPLATES ===")
for key, template in parser.templates.items():
    print(f"\nTemplate {key[2]} from {key[0]}:{key[1]}:")
    for field_name, field_type, field_length in template:
        print(f"  {field_name:25} (type={field_type:3}, len={field_length})")
