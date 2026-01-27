#!/usr/bin/env python3
"""
Recreate Interface Traffic Chart with proper configuration
"""
import requests
import json
import time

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
        response = self.session.post(
            f"{self.url}/api/v1/security/login",
            json={"username": self.username, "password": self.password, "provider": "db"},
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            data = response.json()
            access_token = data.get("access_token")
            if access_token:
                self.session.headers.update({
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json"
                })
                csrf_response = self.session.get(f"{self.url}/api/v1/security/csrf_token/")
                if csrf_response.status_code == 200:
                    csrf_token = csrf_response.json().get("result")
                    if csrf_token:
                        self.session.headers.update({"X-CSRFToken": csrf_token})
                print("✓ Logged in")
                return True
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
    
    def delete_chart(self, chart_id):
        """Delete a chart"""
        response = self.session.delete(f"{self.url}/api/v1/chart/{chart_id}")
        if response.status_code == 200:
            print(f"✓ Deleted chart ID {chart_id}")
            return True
        return False
    
    def delete_dataset(self, dataset_id):
        """Delete a dataset"""
        response = self.session.delete(f"{self.url}/api/v1/dataset/{dataset_id}")
        if response.status_code == 200:
            print(f"✓ Deleted dataset ID {dataset_id}")
            return True
        return False
    
    def create_dataset(self, database_id, sql, table_name):
        """Create a virtual dataset"""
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
            print(f"⚠ Failed to create dataset: {table_name}")
            print(f"  Error: {response.text[:300]}")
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
            print(f"⚠ Failed to create chart")
            print(f"  Error: {response.text[:300]}")
            return None

def main():
    print("=" * 70)
    print("Recreating Interface Traffic Chart")
    print("=" * 70)
    print()
    
    client = SupersetClient(SUPERSET_URL, USERNAME, PASSWORD)
    
    # Get database ID
    db_id = client.get_database_id()
    if not db_id:
        print("✗ Could not find ClickHouse Telegraf database")
        return
    
    print(f"✓ Found database (ID: {db_id})")
    print()
    
    # Delete old chart and dataset
    print("Cleaning up old chart and dataset...")
    client.delete_chart(4)  # Old interface_traffic chart
    time.sleep(0.5)
    client.delete_dataset(5)  # Old interface_traffic dataset
    time.sleep(0.5)
    print()
    
    # Create new dataset with improved query
    print("Creating new dataset...")
    sql = """
        SELECT 
            toDateTime(JSONExtractUInt(metric, 'timestamp')) as time,
            JSONExtractString(JSONExtractString(metric, 'tags'), 'id') as interface,
            JSONExtractString(JSONExtractString(metric, 'tags'), 'source') as device,
            JSONExtractFloat(JSONExtractString(metric, 'fields'), 'octetRate') / 1000000 as rate_mbps,
            CASE 
                WHEN JSONExtractString(metric, 'name') = 'native_ingress_rate' THEN 'Ingress'
                WHEN JSONExtractString(metric, 'name') = 'native_egress_rate' THEN 'Egress'
            END as direction
        FROM (
            SELECT arrayJoin(JSONExtractArrayRaw(raw_json, 'metrics')) as metric
            FROM telegraf.metrics
            WHERE raw_json != ''
        )
        WHERE JSONExtractString(metric, 'name') IN ('native_ingress_rate', 'native_egress_rate')
        ORDER BY time DESC
    """
    
    dataset_id = client.create_dataset(db_id, sql, "interface_traffic_v2")
    if not dataset_id:
        print("✗ Failed to create dataset")
        return
    
    time.sleep(1)
    print()
    
    # Create new chart with explicit configuration
    print("Creating new chart...")
    chart_config = {
        "slice_name": "Interface Traffic Rates (Mbps)",
        "viz_type": "echarts_timeseries_line",
        "datasource_id": dataset_id,
        "datasource_type": "table",
        "query_context": json.dumps({
            "datasource": {
                "id": dataset_id,
                "type": "table"
            },
            "queries": [
                {
                    "time_range": "Last 30 minutes",
                    "granularity": "time",
                    "filters": [],
                    "extras": {
                        "time_grain_sqla": "PT1M"
                    },
                    "columns": ["interface", "direction"],
                    "metrics": [
                        {
                            "expressionType": "SIMPLE",
                            "column": {
                                "column_name": "rate_mbps",
                                "type": "DOUBLE"
                            },
                            "aggregate": "AVG",
                            "label": "AVG(rate_mbps)"
                        }
                    ],
                    "orderby": [],
                    "annotation_layers": [],
                    "row_limit": 10000
                }
            ]
        }),
        "params": json.dumps({
            "datasource": f"{dataset_id}__table",
            "viz_type": "echarts_timeseries_line",
            "x_axis": "time",
            "time_grain_sqla": "PT1M",
            "time_range": "Last 30 minutes",
            "metrics": [
                {
                    "expressionType": "SIMPLE",
                    "column": {
                        "column_name": "rate_mbps",
                        "type": "DOUBLE"
                    },
                    "aggregate": "AVG",
                    "label": "AVG(rate_mbps)"
                }
            ],
            "groupby": ["interface", "direction"],
            "adhoc_filters": [],
            "order_desc": True,
            "row_limit": 10000,
            "color_scheme": "supersetColors",
            "show_legend": True,
            "rich_tooltip": True,
            "markerEnabled": False,
            "zoomable": True,
            "x_axis_time_format": "smart_date",
            "y_axis_format": ".2f",
            "y_axis_title": "Traffic Rate (Mbps)",
            "truncate_metric": True,
            "show_value": False
        })
    }
    
    chart_id = client.create_chart(dataset_id, chart_config)
    
    print()
    print("=" * 70)
    print("✓ Interface Traffic Chart Recreated!")
    print("=" * 70)
    print()
    print(f"New Chart ID: {chart_id}")
    print(f"New Dataset ID: {dataset_id}")
    print()
    print("Access the chart at:")
    print(f"http://localhost:8088/explore/?form_data=%7B%22slice_id%22%3A{chart_id}%7D")
    print()

if __name__ == "__main__":
    main()
