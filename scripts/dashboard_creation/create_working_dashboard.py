#!/usr/bin/env python3
"""
Create NetFlow Dashboard with proper time filters
"""
import requests
import json
import time
import sys

SUPERSET_URL = "http://localhost:8088"
USERNAME = "admin"
PASSWORD = "admin"

class SupersetAPI:
    def __init__(self, url, username, password):
        self.url = url
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.access_token = None
        self.csrf_token = None
        
    def login(self):
        """Login and get access token"""
        print("🔐 Logging in to Superset...")
        login_url = f"{self.url}/api/v1/security/login"
        payload = {
            "username": self.username,
            "password": self.password,
            "provider": "db",
            "refresh": True
        }
        
        response = self.session.post(login_url, json=payload)
        if response.status_code == 200:
            self.access_token = response.json()["access_token"]
            print("✓ Login successful")
            return True
        else:
            print(f"✗ Login failed: {response.text}")
            return False
    
    def get_csrf_token(self):
        """Get CSRF token"""
        csrf_url = f"{self.url}/api/v1/security/csrf_token/"
        headers = {"Authorization": f"Bearer {self.access_token}"}
        
        response = self.session.get(csrf_url, headers=headers)
        if response.status_code == 200:
            self.csrf_token = response.json()["result"]
            return True
        else:
            print(f"✗ Failed to get CSRF token: {response.text}")
            return False
    
    def get_headers(self):
        """Get headers with auth and CSRF"""
        return {
            "Authorization": f"Bearer {self.access_token}",
            "X-CSRFToken": self.csrf_token,
            "Content-Type": "application/json",
            "Referer": self.url
        }
    
    def get_database_id(self):
        """Get ClickHouse database ID"""
        list_url = f"{self.url}/api/v1/database/"
        response = self.session.get(list_url, headers=self.get_headers())
        
        if response.status_code == 200:
            databases = response.json()["result"]
            for db in databases:
                backend = db.get("backend", "").lower()
                db_name = db.get("database_name", "").lower()
                if "clickhouse" in backend or "clickhouse" in db_name:
                    return db["id"]
        return None
    
    def get_dataset_id(self, database_id):
        """Get flows dataset ID"""
        list_url = f"{self.url}/api/v1/dataset/"
        response = self.session.get(list_url, headers=self.get_headers())
        
        if response.status_code == 200:
            datasets = response.json()["result"]
            for ds in datasets:
                if ds.get("table_name") == "flows":
                    return ds["id"]
        return None
    
    def delete_existing_charts(self):
        """Delete existing charts"""
        print("\n🗑️  Deleting old charts...")
        list_url = f"{self.url}/api/v1/chart/"
        response = self.session.get(list_url, headers=self.get_headers())
        
        deleted = 0
        if response.status_code == 200:
            charts = response.json()["result"]
            for chart in charts:
                chart_id = chart["id"]
                delete_url = f"{self.url}/api/v1/chart/{chart_id}"
                del_response = self.session.delete(delete_url, headers=self.get_headers())
                if del_response.status_code in [200, 204]:
                    deleted += 1
        
        print(f"✓ Deleted {deleted} charts")
    
    def delete_existing_dashboards(self):
        """Delete existing dashboards"""
        print("🗑️  Deleting old dashboards...")
        list_url = f"{self.url}/api/v1/dashboard/"
        response = self.session.get(list_url, headers=self.get_headers())
        
        deleted = 0
        if response.status_code == 200:
            dashboards = response.json()["result"]
            for dashboard in dashboards:
                dashboard_id = dashboard["id"]
                delete_url = f"{self.url}/api/v1/dashboard/{dashboard_id}"
                del_response = self.session.delete(delete_url, headers=self.get_headers())
                if del_response.status_code in [200, 204]:
                    deleted += 1
        
        print(f"✓ Deleted {deleted} dashboards")
    
    def create_chart(self, dataset_id, chart_config):
        """Create a chart"""
        chart_url = f"{self.url}/api/v1/chart/"
        
        payload = {
            "datasource_id": dataset_id,
            "datasource_type": "table",
            "slice_name": chart_config["name"],
            "viz_type": chart_config["viz_type"],
            "params": json.dumps(chart_config["params"]),
        }
        
        response = self.session.post(chart_url, headers=self.get_headers(), json=payload)
        
        if response.status_code == 201:
            chart_id = response.json()["id"]
            print(f"  ✓ Created chart: {chart_config['name']} (ID: {chart_id})")
            return chart_id
        else:
            print(f"  ✗ Failed to create chart '{chart_config['name']}': {response.text[:300]}")
            return None
    
    def create_dashboard(self, title, chart_ids):
        """Create dashboard with charts and time filter"""
        print(f"\n🎨 Creating dashboard: {title}...")
        
        dashboard_url = f"{self.url}/api/v1/dashboard/"
        
        # Create positions for charts in a grid layout
        positions = {}
        row_children = {}
        
        for i, chart_id in enumerate(chart_ids):
            if chart_id is None:
                continue
            
            row_idx = i // 2
            
            if row_idx not in row_children:
                row_children[row_idx] = []
            row_children[row_idx].append(f"CHART-{chart_id}")
            
            positions[f"CHART-{chart_id}"] = {
                "children": [],
                "id": f"CHART-{chart_id}",
                "meta": {
                    "chartId": chart_id,
                    "height": 50,
                    "sliceName": f"Chart {chart_id}",
                    "width": 6
                },
                "parents": ["ROOT_ID", f"ROW-{row_idx}"],
                "type": "CHART"
            }
        
        # Add row containers
        for row_idx, children in row_children.items():
            positions[f"ROW-{row_idx}"] = {
                "children": children,
                "id": f"ROW-{row_idx}",
                "meta": {"background": "BACKGROUND_TRANSPARENT"},
                "parents": ["ROOT_ID"],
                "type": "ROW"
            }
        
        # Add native time filter
        metadata = {
            "native_filter_configuration": [
                {
                    "id": "TIME_RANGE",
                    "name": "Time Range",
                    "filterType": "filter_time",
                    "targets": [
                        {
                            "datasetId": chart_ids[0] if chart_ids else 1,
                            "column": {
                                "name": "timestamp"
                            }
                        }
                    ],
                    "defaultDataMask": {
                        "filterState": {
                            "value": "Last week"
                        }
                    },
                    "controlValues": {
                        "defaultValue": "Last week"
                    }
                }
            ]
        }
        
        payload = {
            "dashboard_title": title,
            "slug": title.lower().replace(" ", "-"),
            "published": True,
            "position_json": json.dumps(positions),
            "json_metadata": json.dumps(metadata)
        }
        
        response = self.session.post(dashboard_url, headers=self.get_headers(), json=payload)
        
        if response.status_code == 201:
            dashboard_id = response.json()["id"]
            print(f"✓ Created dashboard (ID: {dashboard_id})")
            print(f"\n🌐 Dashboard URL: {self.url}/superset/dashboard/{dashboard_id}/")
            return dashboard_id
        else:
            print(f"✗ Failed to create dashboard: {response.status_code} - {response.text}")
            return None


def get_chart_configs():
    """Define chart configurations using RAW SQL to avoid Superset query generation issues"""
    
    charts = [
        {
            "name": "Top 20 Source IPs (Last 24h)",
            "viz_type": "table",
            "params": {
                "query_mode": "raw",
                "all_columns": [],
                "order_desc": True,
                "table_timestamp_format": "smart_date",
                "sql": """SELECT 
    ipv4_src_addr as 'Source IP',
    count(*) as 'Flow Count',
    formatReadableSize(sum(in_bytes)) as 'Total Bytes',
    sum(in_pkts) as 'Total Packets'
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 24 HOUR
GROUP BY ipv4_src_addr
ORDER BY sum(in_bytes) DESC
LIMIT 20""",
            }
        },
        {
            "name": "Top 20 Destination IPs (Last 24h)",
            "viz_type": "table",
            "params": {
                "query_mode": "raw",
                "all_columns": [],
                "order_desc": True,
                "table_timestamp_format": "smart_date",
                "sql": """SELECT 
    ipv4_dst_addr as 'Destination IP',
    count(*) as 'Flow Count',
    formatReadableSize(sum(in_bytes)) as 'Total Bytes',
    sum(in_pkts) as 'Total Packets'
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 24 HOUR
GROUP BY ipv4_dst_addr
ORDER BY sum(in_bytes) DESC
LIMIT 20""",
            }
        },
        {
            "name": "Traffic by Protocol (Last 24h)",
            "viz_type": "table",
            "params": {
                "query_mode": "raw",
                "all_columns": [],
                "order_desc": True,
                "table_timestamp_format": "smart_date",
                "sql": """SELECT 
    multiIf(protocol=6,'TCP', protocol=17,'UDP', protocol=1,'ICMP', protocol=47,'GRE', toString(protocol)) as 'Protocol',
    count(*) as 'Flow Count',
    formatReadableSize(sum(in_bytes)) as 'Total Bytes',
    sum(in_pkts) as 'Total Packets'
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 24 HOUR
GROUP BY protocol
ORDER BY sum(in_bytes) DESC""",
            }
        },
        {
            "name": "Top 20 Destination Ports (Last 24h)",
            "viz_type": "table",
            "params": {
                "query_mode": "raw",
                "all_columns": [],
                "order_desc": True,
                "table_timestamp_format": "smart_date",
                "sql": """SELECT 
    l4_dst_port as 'Port',
    count(*) as 'Connections',
    formatReadableSize(sum(in_bytes)) as 'Total Bytes'
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 24 HOUR
  AND l4_dst_port > 0
GROUP BY l4_dst_port
ORDER BY count(*) DESC
LIMIT 20""",
            }
        },
        {
            "name": "Traffic by Country (Last 24h)",
            "viz_type": "table",
            "params": {
                "query_mode": "raw",
                "all_columns": [],
                "order_desc": True,
                "table_timestamp_format": "smart_date",
                "sql": """SELECT 
    src_country as 'Source Country',
    count(*) as 'Flow Count',
    formatReadableSize(sum(in_bytes)) as 'Total Bytes'
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 24 HOUR
  AND src_country != ''
GROUP BY src_country
ORDER BY sum(in_bytes) DESC
LIMIT 15""",
            }
        },
        {
            "name": "Hourly Traffic Summary (Last 24h)",
            "viz_type": "table",
            "params": {
                "query_mode": "raw",
                "all_columns": [],
                "order_desc": True,
                "table_timestamp_format": "smart_date",
                "sql": """SELECT 
    toStartOfHour(timestamp) as 'Hour',
    count(*) as 'Total Flows',
    formatReadableSize(sum(in_bytes)) as 'Total Bytes',
    sum(in_pkts) as 'Total Packets',
    count(DISTINCT ipv4_src_addr) as 'Unique Sources',
    count(DISTINCT ipv4_dst_addr) as 'Unique Destinations'
FROM netflow.flows
WHERE timestamp >= now() - INTERVAL 24 HOUR
GROUP BY toStartOfHour(timestamp)
ORDER BY Hour DESC""",
            }
        },
    ]
    
    return charts


def main():
    print("=" * 60)
    print("NetFlow Dashboard Creator - Working Version")
    print("=" * 60)
    
    api = SupersetAPI(SUPERSET_URL, USERNAME, PASSWORD)
    
    if not api.login():
        sys.exit(1)
    
    if not api.get_csrf_token():
        sys.exit(1)
    
    print("\n📊 Finding existing ClickHouse database...")
    database_id = api.get_database_id()
    if not database_id:
        print("✗ ClickHouse database not found!")
        sys.exit(1)
    print(f"✓ Found database (ID: {database_id})")
    
    print("\n📋 Finding flows dataset...")
    dataset_id = api.get_dataset_id(database_id)
    if not dataset_id:
        print("✗ Flows dataset not found!")
        sys.exit(1)
    print(f"✓ Found dataset (ID: {dataset_id})")
    
    api.delete_existing_dashboards()
    api.delete_existing_charts()
    
    print("\n📈 Creating charts...")
    chart_configs = get_chart_configs()
    chart_ids = []
    
    for config in chart_configs:
        chart_id = api.create_chart(dataset_id, config)
        if chart_id:
            chart_ids.append(chart_id)
        time.sleep(0.5)
    
    if not chart_ids:
        print("\n✗ No charts were created successfully")
        sys.exit(1)
    
    print(f"\n✓ Created {len(chart_ids)} charts")
    
    dashboard_id = api.create_dashboard("NetFlow Analysis Dashboard", chart_ids)
    
    if dashboard_id:
        print("\n" + "=" * 60)
        print("✅ Dashboard created successfully!")
        print("=" * 60)
        print(f"\n🌐 Access your dashboard at:")
        print(f"   {SUPERSET_URL}/superset/dashboard/{dashboard_id}/")
        print(f"\n📊 Charts: {len(chart_ids)}")
        print(f"🔑 Login: {USERNAME} / {PASSWORD}")
        print(f"\n⏰ Default time range: Last week")
        print("💡 Use the time filter in the left sidebar to change the range")
        print("=" * 60)
    else:
        print("\n✗ Failed to create dashboard")
        sys.exit(1)


if __name__ == "__main__":
    main()
