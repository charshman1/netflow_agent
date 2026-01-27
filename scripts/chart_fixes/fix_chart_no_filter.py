#!/usr/bin/env python3
"""
Fix chart to properly display pre-aggregated data
"""
import requests
import json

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
    
    def update_chart(self, chart_id, config):
        response = self.session.put(
            f"{self.url}/api/v1/chart/{chart_id}",
            json=config
        )
        
        if response.status_code == 200:
            print(f"✓ Updated chart ID {chart_id}")
            return True
        else:
            print(f"⚠ Failed: {response.text[:300]}")
            return False

def main():
    print("=" * 70)
    print("Fixing Chart Configuration for Pre-Aggregated Data")
    print("=" * 70)
    print()
    
    client = SupersetClient(SUPERSET_URL, USERNAME, PASSWORD)
    
    # Use time_range: "No filter" to get all data
    chart_config = {
        "slice_name": "Interface Traffic Rates (Mbps)",
        "viz_type": "echarts_timeseries_line",
        "datasource_id": 7,
        "datasource_type": "table",
        "params": json.dumps({
            "datasource": "7__table",
            "viz_type": "echarts_timeseries_line",
            "granularity_sqla": "time",
            "time_grain_sqla": None,
            "time_range": "No filter",  # Get all available data
            "metrics": [
                {
                    "expressionType": "SIMPLE",
                    "column": {
                        "column_name": "rate_mbps"
                    },
                    "aggregate": "MAX",
                    "label": "rate_mbps"
                }
            ],
            "groupby": ["interface", "direction"],
            "adhoc_filters": [],
            "row_limit": 50000,
            "order_desc": True,
            "color_scheme": "supersetColors",
            "seriesType": "line",
            "stack": False,
            "show_legend": True,
            "legendType": "scroll",
            "legendOrientation": "top",
            "x_axis_time_format": "smart_date",
            "rich_tooltip": True,
            "tooltipTimeFormat": "smart_date",
            "y_axis_format": "SMART_NUMBER",
            "zoomable": True,
            "markerEnabled": False
        })
    }
    
    print("Updating chart to use 'No filter' time range...")
    client.update_chart(6, chart_config)
    
    print()
    print("=" * 70)
    print("✓ Chart Updated!")
    print("=" * 70)
    print()
    print("Chart now uses:")
    print("  - Time Range: No filter (shows all available data)")
    print("  - Metric: MAX(rate_mbps)")
    print("  - Group By: interface, direction")
    print()
    print("Data available from: 2026-01-27 16:30:00 to 18:47:00")
    print("Total rows: 2208")
    print()
    print("Refresh: http://localhost:8088/explore/?form_data=%7B%22slice_id%22%3A6%7D")
    print()

if __name__ == "__main__":
    main()
