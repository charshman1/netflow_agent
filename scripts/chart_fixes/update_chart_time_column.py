#!/usr/bin/env python3
"""
Update Chart Configuration to use __time column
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
        """Update chart configuration"""
        response = self.session.put(
            f"{self.url}/api/v1/chart/{chart_id}",
            json=config
        )
        
        if response.status_code == 200:
            print(f"✓ Updated chart ID {chart_id}")
            return True
        else:
            print(f"⚠ Failed to update chart ID {chart_id}")
            print(f"  Error: {response.text[:300]}")
            return False

def main():
    print("=" * 70)
    print("Updating Chart Configuration")
    print("=" * 70)
    print()
    
    client = SupersetClient(SUPERSET_URL, USERNAME, PASSWORD)
    
    # Simplified chart configuration
    chart_config = {
        "slice_name": "Interface Traffic Rates (Mbps)",
        "viz_type": "echarts_timeseries_line",
        "datasource_id": 7,
        "datasource_type": "table",
        "params": json.dumps({
            "datasource": "7__table",
            "viz_type": "echarts_timeseries_line",
            "granularity_sqla": "__time",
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
            "truncate_metric": True,
            "show_empty_columns": True,
            "comparison_type": "values",
            "annotation_layers": [],
            "forecastPeriods": 10,
            "forecastInterval": 0.8,
            "x_axis_title_margin": 15,
            "y_axis_title_margin": 15,
            "y_axis_title_position": "Left",
            "color_scheme": "supersetColors",
            "seriesType": "line",
            "only_total": True,
            "opacity": 0.2,
            "markerSize": 6,
            "zoomable": True,
            "show_legend": True,
            "legendType": "scroll",
            "legendOrientation": "top",
            "x_axis_time_format": "smart_date",
            "rich_tooltip": True,
            "tooltipTimeFormat": "smart_date",
            "y_axis_format": "SMART_NUMBER",
            "y_axis_bounds": [None, None]
        })
    }
    
    print("Updating chart configuration...")
    client.update_chart(6, chart_config)
    
    print()
    print("=" * 70)
    print("✓ Chart Configuration Updated!")
    print("=" * 70)
    print()
    print("Chart now uses:")
    print("  - Time Column: __time")
    print("  - Time Grain: PT1M (1 minute)")
    print("  - Metric: AVG(rate_mbps)")
    print("  - Dimensions: interface, direction")
    print()
    print("Refresh the chart: http://localhost:8088/explore/?form_data=%7B%22slice_id%22%3A6%7D")
    print()

if __name__ == "__main__":
    main()
