#!/usr/bin/env python3
"""
Add Traffic Matrix query
"""
import requests

SUPERSET_URL = 'http://localhost:8088'
session = requests.Session()

# Login
response = session.post(
    f'{SUPERSET_URL}/api/v1/security/login',
    json={'username': 'admin', 'password': 'admin', 'provider': 'db', 'refresh': True}
)
access_token = response.json()['access_token']

# Get CSRF
response = session.get(
    f'{SUPERSET_URL}/api/v1/security/csrf_token/',
    headers={'Authorization': f'Bearer {access_token}'}
)
csrf_token = response.json()['result']

headers = {
    'Authorization': f'Bearer {access_token}',
    'X-CSRFToken': csrf_token,
    'Content-Type': 'application/json',
    'Referer': SUPERSET_URL
}

# Get database ID
response = session.get(f'{SUPERSET_URL}/api/v1/database/', headers=headers)
db_id = None
for db in response.json()['result']:
    if 'clickhouse' in db.get('backend', '').lower():
        db_id = db['id']
        break

# Create the traffic matrix query
sql = """SELECT 
    ipv4_src_addr as 'Source IP',
    ipv4_dst_addr as 'Destination IP',
    count(*) as 'Flow Count',
    formatReadableSize(sum(in_bytes)) as 'Total Bytes',
    sum(in_pkts) as 'Total Packets',
    multiIf(protocol=6,'TCP', protocol=17,'UDP', protocol=1,'ICMP', toString(protocol)) as 'Protocol'
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 24 HOUR
GROUP BY ipv4_src_addr, ipv4_dst_addr, protocol
ORDER BY sum(in_bytes) DESC
LIMIT 50"""

payload = {
    'label': 'Traffic Matrix (Src-Dst Pairs)',
    'db_id': db_id,
    'schema': 'netflow',
    'sql': sql,
    'description': 'NetFlow: Top conversations between source and destination IPs (Last 24h)'
}

response = session.post(
    f'{SUPERSET_URL}/api/v1/saved_query/',
    headers=headers,
    json=payload
)

if response.status_code == 201:
    print('✓ Created "Traffic Matrix (Src-Dst Pairs)" saved query')
    print(f'\nThis query shows the top 50 conversations between')
    print('source and destination IP addresses with:')
    print('  - Flow count')
    print('  - Total bytes (human-readable)')
    print('  - Total packets')
    print('  - Protocol (TCP/UDP/ICMP)')
    print(f'\nAccess at: {SUPERSET_URL}/sqllab')
    print('Go to "Saved Queries" and select "Traffic Matrix (Src-Dst Pairs)"')
else:
    print(f'Failed: {response.status_code} - {response.text}')
