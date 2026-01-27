#!/usr/bin/env python3
"""
Create Standard Telemetry Charts in Superset
Automatically creates datasets, charts, and dashboards for Cisco telemetry data
"""
import requests
import json
import sys
import time

# Superset configuration
SUPERSET_URL = "http://localhost:8088"
USERNAME = "admin"
PASSWORD = "admin"

class SupersetClient:
    def __init__(self, url, username, password):
        self.url = url
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.login()
    
    def login(self):
        """Login to Superset"""
        response = self.session.post(
            f"{self.url}/api/v1/security/login",
            json={"username": self.username, "password": self.password, "provider": "db"},
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            data = response.json()
            access_token = data.get("access_token")
            csrf_token = data.get("csrf_token")
            
            if access_token:
                self.session.headers.update({
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json"
                })
                if csrf_token:
                    self.session.headers.update({"X-CSRFToken": csrf_token})
                
                # Get fresh CSRF token
                csrf_response = self.session.get(f"{self.url}/api/v1/security/csrf_token/")
                if csrf_response.status_code == 200:
                    csrf_data = csrf_response.json()
                    csrf_token = csrf_data.get("result")
                    if csrf_token:
                        self.session.headers.update({"X-CSRFToken": csrf_token})
                
                print("✓ Logged in to Superset")
                return True
        
        print("✗ Failed to login")
        return False
    
    def get_database_id(self, name="ClickHouse Telegraf"):
        """Get database ID by name"""
        response = self.session.get(f"{self.url}/api/v1/database/")
        if response.status_code == 200:
            databases = response.json().get("result", [])
            for db in databases:
                if db.get("database_name") == name:
                    return db.get("id")
        return None
    
    def create_dataset(self, database_id, sql, table_name):
        """Create a virtual dataset from SQL query"""
        dataset_config = {
            "database": database_id,
            "schema": "",
            "table_name": table_name,
            "sql": sql,
            "is_managed_externally": False
        }
        
        response = self.session.post(
            f"{self.url}/api/v1/dataset/",
            json=dataset_config
        )
        
        if response.status_code in [200, 201]:
            data = response.json()
            dataset_id = data.get("id")
            print(f"✓ Created dataset: {table_name} (ID: {dataset_id})")
            return dataset_id
        else:
            # Dataset might already exist, try to find it
            response = self.session.get(f"{self.url}/api/v1/dataset/?q=(filters:!((col:table_name,opr:eq,value:'{table_name}')))")
            if response.status_code == 200:
                result = response.json().get("result", [])
                if result:
                    dataset_id = result[0].get("id")
                    print(f"✓ Dataset exists: {table_name} (ID: {dataset_id})")
                    return dataset_id
            
            print(f"⚠ Could not create/find dataset: {table_name}")
            return None
    
    def create_chart(self, dataset_id, chart_config):
        """Create a chart"""
        response = self.session.post(
            f"{self.url}/api/v1/chart/",
            json=chart_config
        )
        
        if response.status_code in [200, 201]:
            data = response.json()
            chart_id = data.get("id")
            print(f"✓ Created chart: {chart_config['slice_name']} (ID: {chart_id})")
            return chart_id
        else:
            print(f"⚠ Failed to create chart: {chart_config['slice_name']}")
            print(f"  Error: {response.text[:200]}")
            return None
    
    def create_dashboard(self, title, chart_ids):
        """Create a dashboard with charts"""
        # Build dashboard layout
        position_json = {}
        y_offset = 0
        
        for idx, chart_id in enumerate(chart_ids):
            position_json[f"CHART-{chart_id}"] = {
                "type": "CHART",
                "id": chart_id,
                "children": [],
                "meta": {
                    "width": 6,
                    "height": 50,
                    "chartId": chart_id
                }
            }
        
        dashboard_config = {
            "dashboard_title": title,
            "slug": title.lower().replace(" ", "-"),
            "published": True,
            "position_json": json.dumps(position_json)
        }
        
        response = self.session.post(
            f"{self.url}/api/v1/dashboard/",
            json=dashboard_config
        )
        
        if response.status_code in [200, 201]:
            data = response.json()
            dashboard_id = data.get("id")
            print(f"✓ Created dashboard: {title} (ID: {dashboard_id})")
            return dashboard_id
        else:
            print(f"⚠ Failed to create dashboard: {title}")
            return None

def main():
    print("=" * 70)
    print("Creating Standard Telemetry Charts in Superset")
    print("=" * 70)
    print()
    
    client = SupersetClient(SUPERSET_URL, USERNAME, PASSWORD)
    
    # Get ClickHouse database ID
    db_id = client.get_database_id()
    if not db_id:
        print("✗ Could not find ClickHouse Telegraf database")
        sys.exit(1)
    
    print(f"✓ Found database (ID: {db_id})")
    print()
    
    # Define SQL queries for datasets
    datasets = [
        {
            "name": "cpu_metrics",
            "sql": """
                SELECT 
                    toDateTime(JSONExtractUInt(raw_json, 'timestamp')) as time,
                    JSONExtractString(JSONExtractString(raw_json, 'tags'), 'source') as device,
                    JSONExtractFloat(JSONExtractString(raw_json, 'fields'), 'used') as cpu_used
                FROM telegraf.metrics
                WHERE JSONExtractString(raw_json, 'name') = 'native_cpu_load'
                AND JSONExtractFloat(JSONExtractString(raw_json, 'fields'), 'used') > 0
            """
        },
        {
            "name": "memory_metrics",
            "sql": """
                SELECT 
                    toDateTime(JSONExtractUInt(raw_json, 'timestamp')) as time,
                    JSONExtractString(JSONExtractString(raw_json, 'tags'), 'source') as device,
                    JSONExtractFloat(JSONExtractString(raw_json, 'fields'), 'used') as mem_used,
                    JSONExtractFloat(JSONExtractString(raw_json, 'fields'), 'total') as mem_total
                FROM telegraf.metrics
                WHERE JSONExtractString(raw_json, 'name') = 'native_mem_usage'
            """
        },
        {
            "name": "interface_traffic",
            "sql": """
                SELECT 
                    toDateTime(JSONExtractUInt(raw_json, 'timestamp')) as time,
                    JSONExtractString(JSONExtractString(raw_json, 'tags'), 'id') as interface,
                    JSONExtractFloat(JSONExtractString(raw_json, 'fields'), 'octets') as bytes,
                    JSONExtractFloat(JSONExtractString(raw_json, 'fields'), 'octetRate') as rate_bps,
                    JSONExtractString(raw_json, 'name') as direction
                FROM telegraf.metrics
                WHERE JSONExtractString(raw_json, 'name') IN ('native_ingress_rate', 'native_egress_rate')
            """
        },
        {
            "name": "bgp_peers",
            "sql": """
                SELECT 
                    toDateTime(JSONExtractUInt(raw_json, 'timestamp')) as time,
                    JSONExtractString(JSONExtractString(raw_json, 'tags'), 'source') as device,
                    JSONExtractFloat(JSONExtractString(raw_json, 'fields'), 'numEstPeers') as established_peers,
                    JSONExtractFloat(JSONExtractString(raw_json, 'fields'), 'numPeers') as total_peers
                FROM telegraf.metrics
                WHERE JSONExtractString(raw_json, 'name') IN ('native_bgp_established_peers', 'native_bgp_configured_peers')
            """
        }
    ]
    
    # Create datasets
    print("Creating datasets...")
    dataset_ids = {}
    for ds in datasets:
        ds_id = client.create_dataset(db_id, ds["sql"], ds["name"])
        if ds_id:
            dataset_ids[ds["name"]] = ds_id
            time.sleep(0.5)  # Rate limiting
    
    print()
    
    if not dataset_ids:
        print("✗ No datasets created")
        sys.exit(1)
    
    # Define charts
    charts_to_create = []
    chart_ids = []
    
    # CPU Usage Chart
    if "cpu_metrics" in dataset_ids:
        charts_to_create.append({
            "slice_name": "CPU Usage Over Time",
            "viz_type": "echarts_timeseries_line",
            "datasource_id": dataset_ids["cpu_metrics"],
            "datasource_type": "table",
            "params": json.dumps({
                "metrics": ["cpu_used"],
                "groupby": ["device"],
                "time_range": "Last hour",
                "time_grain_sqla": "PT1M",
                "show_legend": True,
                "rich_tooltip": True
            })
        })
    
    # Memory Usage Chart
    if "memory_metrics" in dataset_ids:
        charts_to_create.append({
            "slice_name": "Memory Usage",
            "viz_type": "echarts_timeseries_bar",
            "datasource_id": dataset_ids["memory_metrics"],
            "datasource_type": "table",
            "params": json.dumps({
                "metrics": ["mem_used"],
                "groupby": ["device"],
                "time_range": "Last hour"
            })
        })
    
    # Interface Traffic Chart
    if "interface_traffic" in dataset_ids:
        charts_to_create.append({
            "slice_name": "Interface Traffic Rates",
            "viz_type": "echarts_timeseries_line",
            "datasource_id": dataset_ids["interface_traffic"],
            "datasource_type": "table",
            "params": json.dumps({
                "metrics": ["rate_bps"],
                "groupby": ["interface", "direction"],
                "time_range": "Last 30 minutes"
            })
        })
    
    # BGP Peers Chart
    if "bgp_peers" in dataset_ids:
        charts_to_create.append({
            "slice_name": "BGP Peer Status",
            "viz_type": "big_number_total",
            "datasource_id": dataset_ids["bgp_peers"],
            "datasource_type": "table",
            "params": json.dumps({
                "metric": "established_peers",
                "time_range": "Last 5 minutes"
            })
        })
    
    # Create charts
    print("Creating charts...")
    for chart_config in charts_to_create:
        chart_id = client.create_chart(dataset_ids.get(chart_config["datasource_id"]), chart_config)
        if chart_id:
            chart_ids.append(chart_id)
        time.sleep(0.5)
    
    print()
    
    # Create dashboard
    if chart_ids:
        print("Creating dashboard...")
        dashboard_id = client.create_dashboard("Cisco Telemetry Dashboard", chart_ids)
    
    print()
    print("=" * 70)
    print("✓ Setup Complete!")
    print("=" * 70)
    print()
    print(f"Access Superset at: {SUPERSET_URL}")
    print(f"Datasets created: {len(dataset_ids)}")
    print(f"Charts created: {len(chart_ids)}")
    print()
    print("Go to Dashboards to view 'Cisco Telemetry Dashboard'")
    print()

if __name__ == "__main__":
    main()
