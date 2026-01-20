#!/usr/bin/env python3
"""
NetFlow packet sniffer to diagnose template issues
"""
import socket
import struct

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(('0.0.0.0', 2056))  # Use different port to not interfere

print("Listening on port 2056 for NetFlow packets from Cisco ISR...")
print("Configure your router to send to port 2056 temporarily, or we'll capture from 2055")
print()

while True:
    try:
        data, addr = sock.recvfrom(65535)
        print(f"\n{'='*60}")
        print(f"Received {len(data)} bytes from {addr[0]}:{addr[1]}")
        
        if len(data) < 20:
            print("Packet too short")
            continue
        
        # Parse NetFlow v9 header
        header = struct.unpack('!HHIIIHH', data[:20])
        version = header[0]
        count = header[1]
        sys_uptime = header[2]
        unix_secs = header[3]
        sequence = header[4]
        source_id = header[5]
        
        print(f"Version: {version}")
        print(f"Count: {count}")
        print(f"Sequence: {sequence}")
        print(f"Source ID: {source_id}")
        
        if version != 9:
            print(f"Not NetFlow v9!")
            continue
        
        # Parse flowsets
        offset = 20
        flowset_num = 0
        while offset + 4 <= len(data):
            flowset_id, flowset_length = struct.unpack('!HH', data[offset:offset+4])
            print(f"  Flowset #{flowset_num}: ID={flowset_id}, Length={flowset_length}")
            
            if flowset_id == 0:
                print(f"    ** TEMPLATE FLOWSET **")
                # Parse template details
                toffset = offset + 4
                while toffset + 4 <= offset + flowset_length:
                    template_id, field_count = struct.unpack('!HH', data[toffset:toffset+4])
                    print(f"      Template ID: {template_id}, Fields: {field_count}")
                    toffset += 4 + (field_count * 4)
            elif flowset_id == 1:
                print(f"    ** OPTIONS TEMPLATE FLOWSET **")
            elif flowset_id > 255:
                print(f"    ** DATA FLOWSET (template {flowset_id}) **")
            
            offset += flowset_length
            flowset_num += 1
        
    except KeyboardInterrupt:
        print("\nStopped")
        break
    except Exception as e:
        print(f"Error: {e}")
