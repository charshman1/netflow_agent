#!/usr/bin/env python3
"""
Fix column name mismatch - use 'time' instead of '__time'
"""
import requests
import json
import time as time_module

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
    
    def update_dataset_sql(self, dataset_id, sql):
        """Update dataset SQL query"""
        response = self.session.put(
            f"{self.url}/api/v1/dataset/{dataset_id}",
            json={"sql": sql}
        )
        
        if response.status_code == 200:
            print(f"✓ Updated dataset ID {dataset_id}")
            return True
        else:
            print(f"⚠ Failed to update dataset ID {dataset_id}")
            return False
    
    def refresh_dataset(self, dataset_id):
        """Refresh dataset columns"""
        response = self.session.put(
            f"{self.url}/api/v1/dataset/{dataset_id}/refresh"
        )
        
        if response.status_code == 200:
            print(f"✓ Refreshed dataset ID {dataset_id}")
            return True
        return False
    
    def update_chart(self, chart_id, config):
        """Update chart configuration"""
        response = self.session.put(
            f"{self.url}/api/v1/chart/{chart_id}",
            json=config
        )
        
        if response.status_code == 200:
            print(f"✓ Updated chart ID {chart_id}")
            return True
        else:
            print(f"⚠ Failed to update chart")
            return False

def main():
    print("=" * 70)
    print("Fixing Time Column Name Mismatch")
    print("=" * 70)
    print()
    
    client = SupersetClient(SUPERSET_URL, USERNAME, PASSWORD)
    
    # Update dataset to use 'time' column name (not '__time')
    sql = """
        SELECT 
            toDateTime(JSONExtractUInt(metric, 'timestamp')) as time,
            JSONExtractString(JSONExtractString(metric, 'tags'), 'id') as interface,
            CASE 
                WHEN JSONExtractString(metric, 'name') = 'native_ingress_rate' THEN 'Ingress'
                WHEN JSONExtractString(metric, 'name') = 'native_egress_rate' THEN 'Egress'
            END as direction,
            JSONExtractFloat(JSONExtractString(metric, 'fields'), 'octetRate') / 1000000 as rate_mbps
        FROM (
            SELECT arrayJoin(JSONExtractArrayRaw(raw_json, 'metrics')) as metric
            FROM telegraf.metrics
            WHERE raw_json != ''
        )
        WHERE JSONExtractString(metric, 'name') IN ('native_ingress_rate', 'native_egress_rate')
        AND rate_mbps > 0
    """
    
    print("Updating dataset to use 'time' column...")
    client.update_dataset_sql(7, sql)
    time_module.sleep(1)
    
    print("Refreshing dataset columns...")
    client.refresh_dataset(7)
    time_module.sleep(1)
    
    print("Updating chart to use 'time' as granularity column...")
    chart_config = {
        "slice_name": "Interface Traffic Rates (Mbps)",
        "viz_type": "echarts_timeseries_line",
        "datasource_id": 7,
        "datasource_type": "table",
        "params": json.dumps({
            "datasource": "7__table",
            "viz_type": "echarts_timeseries_line",
            "granularity_sqla": "time",
            "time_grain_sqla": "PT1M",
            "time_range": "Last 30 minutes",
            "metrics": [
                {
                    "expressionType": "SIMPLE",
                    "column": {
                        "column_name": "rate_mbps",
                        "type": "DOUBLE PRECISION"
                    },
                    "aggregate": "AVG",
                    "label": "AVG(rate_mbps)"
                }
            ],
            "groupby": ["interface", "direction"],
            "adhoc_filters": [],
            "order_desc": True,
            "row_limit": 50000,
            "color_scheme": "supersetColors",
            "zoomable": True,
            "show_legend": True,
            "legendType": "scroll",
            "legendOrientation": "top",
            "x_axis_time_format": "smart_date",
            "rich_tooltip": True,
            "y_axis_format": "SMART_NUMBER"
        })
    }
    
    client.update_chart(6, chart_config)
    
    print()
    print("=" * 70)
    print("✓ Fixed Time Column!")
    print("=" * 70)
    print()
    print("Dataset now returns 'time' column (not '__time')")
    print("Chart configured to use 'time' as granularity_sqla")
    print()
    print("Refresh chart: http://localhost:8088/explore/?form_data=%7B%22slice_id%22%3A6%7D")
    print()

if __name__ == "__main__":
    main()
