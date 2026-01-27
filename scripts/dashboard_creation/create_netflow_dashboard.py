#!/usr/bin/env python3
"""
Create NetFlow Dashboard in Superset with ClickHouse data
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
    
    def create_database(self):
        """Create or get ClickHouse database connection"""
        print("\n📊 Setting up ClickHouse database connection...")
        
        # Check if database already exists
        list_url = f"{self.url}/api/v1/database/"
        response = self.session.get(list_url, headers=self.get_headers())
        
        if response.status_code == 200:
            databases = response.json()["result"]
            for db in databases:
                if "clickhouse" in db.get("sqlalchemy_uri", "").lower():
                    print(f"✓ Found existing ClickHouse database (ID: {db['id']})")
                    return db["id"]
        
        # Create new database
        db_url = f"{self.url}/api/v1/database/"
        payload = {
            "database_name": "NetFlow ClickHouse",
            "sqlalchemy_uri": "clickhouse+native://default@localhost:9000/netflow",
            "expose_in_sqllab": True,
            "allow_ctas": False,
            "allow_cvas": False,
            "allow_dml": False,
        }
        
        response = self.session.post(db_url, headers=self.get_headers(), json=payload)
        
        if response.status_code == 201:
            db_id = response.json()["id"]
            print(f"✓ Created ClickHouse database (ID: {db_id})")
            return db_id
        else:
            print(f"✗ Failed to create database: {response.status_code} - {response.text}")
            return None
    
    def create_dataset(self, database_id):
        """Create dataset for flows table"""
        print("\n📋 Creating flows dataset...")
        
        # Check if dataset already exists
        list_url = f"{self.url}/api/v1/dataset/"
        response = self.session.get(list_url, headers=self.get_headers())
        
        if response.status_code == 200:
            datasets = response.json()["result"]
            for ds in datasets:
                if ds.get("table_name") == "flows" and ds.get("database", {}).get("id") == database_id:
                    print(f"✓ Found existing flows dataset (ID: {ds['id']})")
                    return ds["id"]
        
        # Create new dataset
        dataset_url = f"{self.url}/api/v1/dataset/"
        payload = {
            "database": database_id,
            "schema": "netflow",
            "table_name": "flows"
        }
        
        response = self.session.post(dataset_url, headers=self.get_headers(), json=payload)
        
        if response.status_code == 201:
            dataset_id = response.json()["id"]
            print(f"✓ Created flows dataset (ID: {dataset_id})")
            return dataset_id
        else:
            print(f"✗ Failed to create dataset: {response.status_code} - {response.text}")
            return None
    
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
            print(f"  ✗ Failed to create chart '{chart_config['name']}': {response.text[:200]}")
            return None
    
    def create_dashboard(self, title, chart_ids):
        """Create dashboard with charts"""
        print(f"\n🎨 Creating dashboard: {title}...")
        
        dashboard_url = f"{self.url}/api/v1/dashboard/"
        
        # Create positions for charts in a grid layout
        positions = {}
        row = 0
        col = 0
        chart_height = 50
        chart_width = 6  # 12 columns total, so 2 charts per row
        
        for i, chart_id in enumerate(chart_ids):
            if chart_id is None:
                continue
                
            positions[f"CHART-{chart_id}"] = {
                "children": [],
                "id": f"CHART-{chart_id}",
                "meta": {
                    "chartId": chart_id,
                    "height": chart_height,
                    "sliceName": f"Chart {chart_id}",
                    "width": chart_width
                },
                "parents": ["ROOT_ID", f"ROW-{row}"],
                "type": "CHART"
            }
            
            # Position in grid
            col += chart_width
            if col >= 12:
                col = 0
                row += 1
        
        # Add row containers
        current_row = 0
        for i in range(row + 1):
            positions[f"ROW-{i}"] = {
                "children": [f"CHART-{cid}" for cid in chart_ids if cid is not None][i*2:(i+1)*2],
                "id": f"ROW-{i}",
                "meta": {"background": "BACKGROUND_TRANSPARENT"},
                "parents": ["ROOT_ID"],
                "type": "ROW"
            }
        
        payload = {
            "dashboard_title": title,
            "slug": title.lower().replace(" ", "-"),
            "published": True,
            "position_json": json.dumps(positions)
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
    """Define chart configurations for NetFlow dashboard"""
    
    charts = [
        {
            "name": "Traffic Over Time (bps)",
            "viz_type": "echarts_timeseries_line",
            "params": {
                "metrics": ["SUM(in_bytes) * 8 / 60"],
                "time_grain_sqla": "PT1M",
                "time_range": "Last hour",
                "x_axis": "timestamp",
                "y_axis_format": ".3s",
                "show_legend": True,
                "rich_tooltip": True,
            }
        },
        {
            "name": "Top Source IPs",
            "viz_type": "table",
            "params": {
                "groupby": ["ipv4_src_addr"],
                "metrics": ["COUNT(*)", "SUM(in_bytes)", "SUM(in_pkts)"],
                "time_range": "Last hour",
                "row_limit": 20,
                "order_desc": True,
                "orderby": [["SUM(in_bytes)", False]]
            }
        },
        {
            "name": "Top Destination IPs",
            "viz_type": "table",
            "params": {
                "groupby": ["ipv4_dst_addr"],
                "metrics": ["COUNT(*)", "SUM(in_bytes)", "SUM(in_pkts)"],
                "time_range": "Last hour",
                "row_limit": 20,
                "order_desc": True,
                "orderby": [["SUM(in_bytes)", False]]
            }
        },
        {
            "name": "Traffic by Protocol",
            "viz_type": "pie",
            "params": {
                "groupby": ["protocol"],
                "metric": "SUM(in_bytes)",
                "time_range": "Last hour",
                "row_limit": 10,
            }
        },
        {
            "name": "Top Destination Ports",
            "viz_type": "echarts_timeseries_bar",
            "params": {
                "groupby": ["l4_dst_port"],
                "metrics": ["COUNT(*)"],
                "time_range": "Last hour",
                "row_limit": 20,
                "order_desc": True,
            }
        },
        {
            "name": "Flow Count Over Time",
            "viz_type": "echarts_area",
            "params": {
                "metrics": ["COUNT(*)"],
                "time_grain_sqla": "PT1M",
                "time_range": "Last hour",
                "x_axis": "timestamp",
                "show_legend": True,
            }
        },
        {
            "name": "Traffic by Source Country",
            "viz_type": "table",
            "params": {
                "groupby": ["src_country"],
                "metrics": ["COUNT(*)", "SUM(in_bytes)"],
                "time_range": "Last hour",
                "row_limit": 15,
                "order_desc": True,
            }
        },
        {
            "name": "Traffic by Destination Country",
            "viz_type": "table",
            "params": {
                "groupby": ["dst_country"],
                "metrics": ["COUNT(*)", "SUM(in_bytes)"],
                "time_range": "Last hour",
                "row_limit": 15,
                "order_desc": True,
            }
        },
    ]
    
    return charts


def main():
    print("=" * 60)
    print("NetFlow Dashboard Creator for Apache Superset")
    print("=" * 60)
    
    # Initialize API
    api = SupersetAPI(SUPERSET_URL, USERNAME, PASSWORD)
    
    # Login
    if not api.login():
        sys.exit(1)
    
    # Get CSRF token
    if not api.get_csrf_token():
        sys.exit(1)
    
    # Create database connection
    database_id = api.create_database()
    if not database_id:
        sys.exit(1)
    
    # Create dataset
    dataset_id = api.create_dataset(database_id)
    if not dataset_id:
        sys.exit(1)
    
    # Create charts
    print("\n📈 Creating charts...")
    chart_configs = get_chart_configs()
    chart_ids = []
    
    for config in chart_configs:
        chart_id = api.create_chart(dataset_id, config)
        if chart_id:
            chart_ids.append(chart_id)
        time.sleep(0.5)  # Rate limiting
    
    if not chart_ids:
        print("\n✗ No charts were created successfully")
        sys.exit(1)
    
    print(f"\n✓ Created {len(chart_ids)} charts")
    
    # Create dashboard
    dashboard_id = api.create_dashboard("NetFlow Analysis Dashboard", chart_ids)
    
    if dashboard_id:
        print("\n" + "=" * 60)
        print("✅ Dashboard created successfully!")
        print("=" * 60)
        print(f"\n🌐 Access your dashboard at:")
        print(f"   {SUPERSET_URL}/superset/dashboard/{dashboard_id}/")
        print(f"\n📊 Total charts: {len(chart_ids)}")
        print(f"🔑 Login: {USERNAME} / {PASSWORD}")
        print("\n💡 Tip: You can customize charts by clicking the pencil icon")
        print("=" * 60)
    else:
        print("\n✗ Failed to create dashboard")
        sys.exit(1)


if __name__ == "__main__":
    main()
