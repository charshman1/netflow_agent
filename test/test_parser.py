#!/usr/bin/env python3
"""Test the NetFlow parser with captured pcap data"""

import struct
import socket
import logging
from netflow_parser import NetFlowV9Parser

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

parser = NetFlowV9Parser()

# Read pcap file and extract NetFlow packets
with open('/tmp/netflow_debug.pcap', 'rb') as f:
    pcap_header = f.read(24)
    
    packet_count = 0
    flow_count = 0
    
    while packet_count < 20:
        pkt_header = f.read(16)
        if len(pkt_header) < 16:
            break
        
        ts_sec, ts_usec, incl_len, orig_len = struct.unpack('IIII', pkt_header)
        pkt_data = f.read(incl_len)
        
        # Try to find NetFlow v9 data
        for offset in range(40, 60):
            if len(pkt_data) >= offset + 20:
                try:
                    version = struct.unpack('!H', pkt_data[offset:offset+2])[0]
                    if version == 9:
                        nf_data = pkt_data[offset:]
                        
                        # Parse with our parser
                        flows = parser.parse_packet(nf_data, "172.16.16.2")
                        
                        if flows:
                            flow_count += len(flows)
                            print(f"\nPacket {packet_count}: Got {len(flows)} flows!")
                            for flow in flows[:2]:  # Show first 2 flows
                                print(f"  - Flow: src={flow.get('ipv4_src_addr')} dst={flow.get('ipv4_dst_addr')} "
                                      f"proto={flow.get('protocol')} bytes={flow.get('in_bytes')}")
                        
                        break
                except Exception as e:
                    pass
        
        packet_count += 1

print(f"\n=== SUMMARY ===")
print(f"Processed {packet_count} packets")
print(f"Extracted {flow_count} flows")
print(f"Templates stored: {len(parser.templates)}")
for key, template in parser.templates.items():
    print(f"  Template {key}: {len(template)} fields")
