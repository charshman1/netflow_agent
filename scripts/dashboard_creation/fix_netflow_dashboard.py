#!/usr/bin/env python3
"""
Fix and recreate NetFlow Dashboard with proper metric definitions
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
        """Create dashboard with charts"""
        print(f"\n🎨 Creating dashboard: {title}...")
        
        dashboard_url = f"{self.url}/api/v1/dashboard/"
        
        # Create positions for charts in a grid layout
        positions = {}
        row = 0
        chart_height = 50
        chart_width = 6  # 12 columns total, so 2 charts per row
        
        row_children = {}
        for i, chart_id in enumerate(chart_ids):
            if chart_id is None:
                continue
            
            row_idx = i // 2
            col = (i % 2) * 6
            
            if row_idx not in row_children:
                row_children[row_idx] = []
            row_children[row_idx].append(f"CHART-{chart_id}")
            
            positions[f"CHART-{chart_id}"] = {
                "children": [],
                "id": f"CHART-{chart_id}",
                "meta": {
                    "chartId": chart_id,
                    "height": chart_height,
                    "sliceName": f"Chart {chart_id}",
                    "width": chart_width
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


def create_adhoc_metric(column, aggregate, label):
    """Create an adhoc metric in Superset format"""
    return {
        "expressionType": "SIMPLE",
        "column": {"column_name": column} if column else None,
        "aggregate": aggregate,
        "label": label,
        "optionName": f"metric_{label.replace(' ', '_').lower()}"
    }


def get_chart_configs():
    """Define chart configurations for NetFlow dashboard"""
    
    # Use No filter - embed time constraints in SQL where needed
    time_range = "No filter"
    
    charts = [
        {
            "name": "Traffic Over Time (bps)",
            "viz_type": "echarts_timeseries_line",
            "params": {
                "adhoc_filters": [],
                "metrics": [
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "sum(in_bytes) * 8 / 60",
                        "label": "Bits per Second",
                    }
                ],
                "time_grain_sqla": "PT1M",
                "time_range": time_range,
                "granularity_sqla": "timestamp",
                "x_axis": "timestamp",
                "y_axis_format": "SMART_NUMBER",
                "show_legend": True,
                "rich_tooltip": True,
            }
        },
        {
            "name": "Top Source IPs",
            "viz_type": "table",
            "params": {
                "adhoc_filters": [],
                "groupby": ["ipv4_src_addr"],
                "metrics": [
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "count(*)",
                        "label": "Flow Count",
                    },
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "sum(in_bytes)",
                        "label": "Total Bytes",
                    },
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "sum(in_pkts)",
                        "label": "Total Packets",
                    }
                ],
                "time_range": time_range,
                "granularity_sqla": "timestamp",
                "row_limit": 20,
                "order_desc": True,
                "query_mode": "aggregate",
            }
        },
        {
            "name": "Top Destination IPs",
            "viz_type": "table",
            "params": {
                "adhoc_filters": [],
                "groupby": ["ipv4_dst_addr"],
                "metrics": [
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "count(*)",
                        "label": "Flow Count",
                    },
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "sum(in_bytes)",
                        "label": "Total Bytes",
                    },
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "sum(in_pkts)",
                        "label": "Total Packets",
                    }
                ],
                "time_range": time_range,
                "granularity_sqla": "timestamp",
                "row_limit": 20,
                "order_desc": True,
                "query_mode": "aggregate",
            }
        },
        {
            "name": "Traffic by Protocol",
            "viz_type": "pie",
            "params": {
                "adhoc_filters": [],
                "groupby": ["protocol"],
                "metric": {
                    "expressionType": "SQL",
                    "sqlExpression": "sum(in_bytes)",
                    "label": "Total Bytes",
                },
                "time_range": time_range,
                "granularity_sqla": "timestamp",
                "row_limit": 10,
                "show_legend": True,
            }
        },
        {
            "name": "Top Destination Ports",
            "viz_type": "echarts_timeseries_bar",
            "params": {
                "adhoc_filters": [],
                "groupby": ["l4_dst_port"],
                "metrics": [
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "count(*)",
                        "label": "Connection Count",
                    }
                ],
                "time_range": time_range,
                "granularity_sqla": "timestamp",
                "time_grain_sqla": "PT1M",
                "row_limit": 15,
                "order_desc": True,
            }
        },
        {
            "name": "Flow Count Over Time",
            "viz_type": "echarts_area",
            "params": {
                "adhoc_filters": [],
                "metrics": [
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "count(*)",
                        "label": "Flow Count",
                    }
                ],
                "time_grain_sqla": "PT1M",
                "time_range": time_range,
                "granularity_sqla": "timestamp",
                "show_legend": True,
            }
        },
        {
            "name": "Traffic by Source Country",
            "viz_type": "table",
            "params": {
                "adhoc_filters": [],
                "groupby": ["src_country"],
                "metrics": [
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "count(*)",
                        "label": "Flow Count",
                    },
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "sum(in_bytes)",
                        "label": "Total Bytes",
                    }
                ],
                "time_range": time_range,
                "granularity_sqla": "timestamp",
                "row_limit": 15,
                "order_desc": True,
                "query_mode": "aggregate",
            }
        },
        {
            "name": "Packets Over Time",
            "viz_type": "echarts_timeseries_smooth",
            "params": {
                "adhoc_filters": [],
                "metrics": [
                    {
                        "expressionType": "SQL",
                        "sqlExpression": "sum(in_pkts)",
                        "label": "Packet Count",
                    }
                ],
                "time_grain_sqla": "PT1M",
                "time_range": time_range,
                "granularity_sqla": "timestamp",
                "show_legend": True,
                "rich_tooltip": True,
            }
        },
    ]
    
    return charts


def main():
    print("=" * 60)
    print("NetFlow Dashboard Fix & Recreate")
    print("=" * 60)
    
    # Initialize API
    api = SupersetAPI(SUPERSET_URL, USERNAME, PASSWORD)
    
    # Login
    if not api.login():
        sys.exit(1)
    
    # Get CSRF token
    if not api.get_csrf_token():
        sys.exit(1)
    
    # Get existing database and dataset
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
    
    # Delete existing content
    api.delete_existing_dashboards()
    api.delete_existing_charts()
    
    # Create charts with fixed configurations
    print("\n📈 Creating charts with proper metrics...")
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
        print("✅ Dashboard recreated successfully!")
        print("=" * 60)
        print(f"\n🌐 Access your dashboard at:")
        print(f"   {SUPERSET_URL}/superset/dashboard/{dashboard_id}/")
        print(f"\n📊 Total charts: {len(chart_ids)}")
        print(f"🔑 Login: {USERNAME} / {PASSWORD}")
        print("\n💡 All metrics are now using SQL expressions")
        print("=" * 60)
    else:
        print("\n✗ Failed to create dashboard")
        sys.exit(1)


if __name__ == "__main__":
    main()
