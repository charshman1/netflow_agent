#!/usr/bin/env python3
"""
Add time series query for top flows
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

# Create time series query for top 10 flows
sql = """WITH top_sources AS (
    SELECT ipv4_src_addr
    FROM netflow.flows
    WHERE timestamp >= now() - INTERVAL 24 HOUR
    GROUP BY ipv4_src_addr
    ORDER BY sum(in_bytes) DESC
    LIMIT 10
)
SELECT 
    toStartOfInterval(timestamp, INTERVAL 5 MINUTE) as __timestamp,
    ipv4_src_addr,
    sum(in_bytes) * 8 / 300 as bps
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 24 HOUR
  AND ipv4_src_addr IN (SELECT ipv4_src_addr FROM top_sources)
GROUP BY __timestamp, ipv4_src_addr
ORDER BY __timestamp, ipv4_src_addr"""

payload = {
    'label': 'Top 10 Flows Over Time',
    'db_id': db_id,
    'schema': 'netflow',
    'sql': sql,
    'description': 'NetFlow: Time series of top 10 source IPs by bandwidth (Last 24h, 5-min intervals)'
}

response = session.post(
    f'{SUPERSET_URL}/api/v1/saved_query/',
    headers=headers,
    json=payload
)

if response.status_code == 201:
    print('✓ Created "Top 10 Flows Over Time" saved query')
    print(f'\nThis query shows bandwidth over time for the top 10 source IPs')
    print('  - Time intervals: 5 minutes')
    print('  - Metric: bps (bits per second)')
    print('  - Period: Last 24 hours')
    print('  - Time column: __timestamp (X-axis)')
    print('  - Series: ipv4_src_addr')
    print(f'\n📊 To create a chart:')
    print(f'  1. Go to: {SUPERSET_URL}/sqllab')
    print('  2. Open "Saved Queries" → "Top 10 Flows Over Time"')
    print('  3. Click "Run" to see the data')
    print('  4. Click "Create Chart" button')
    print('  5. Superset will auto-detect __timestamp as the X-axis')
    print('  6. Chart will show bandwidth trends for top 10 IPs over time')
else:
    print(f'Failed: {response.status_code} - {response.text}')
