#!/usr/bin/env python3
"""
Fix Chart Configurations - Add proper metrics and dimensions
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
    
    def get_chart(self, chart_id):
        """Get chart details"""
        response = self.session.get(f"{self.url}/api/v1/chart/{chart_id}")
        if response.status_code == 200:
            return response.json().get("result")
        return None
    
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
            print(f"  Status: {response.status_code}")
            print(f"  Error: {response.text[:300]}")
            return False

def main():
    print("=" * 70)
    print("Fixing Chart Configurations")
    print("=" * 70)
    print()
    
    client = SupersetClient(SUPERSET_URL, USERNAME, PASSWORD)
    
    # Chart configurations with proper metrics and dimensions
    chart_configs = {
        2: {  # CPU Usage Over Time
            "slice_name": "CPU Usage Over Time",
            "viz_type": "echarts_timeseries_line",
            "params": json.dumps({
                "datasource": "3__table",
                "viz_type": "echarts_timeseries_line",
                "x_axis": "time",
                "metrics": [
                    {
                        "expressionType": "SIMPLE",
                        "column": {
                            "column_name": "cpu_used",
                            "type": "DOUBLE"
                        },
                        "aggregate": "AVG",
                        "label": "AVG(cpu_used)"
                    }
                ],
                "groupby": ["device"],
                "time_range": "Last hour",
                "time_grain_sqla": "PT1M",
                "show_legend": True,
                "rich_tooltip": True,
                "color_scheme": "supersetColors"
            })
        },
        3: {  # Memory Usage
            "slice_name": "Memory Usage",
            "viz_type": "echarts_timeseries_bar",
            "params": json.dumps({
                "datasource": "4__table",
                "viz_type": "echarts_timeseries_bar",
                "x_axis": "time",
                "metrics": [
                    {
                        "expressionType": "SIMPLE",
                        "column": {
                            "column_name": "mem_used",
                            "type": "DOUBLE"
                        },
                        "aggregate": "AVG",
                        "label": "AVG(mem_used)"
                    }
                ],
                "groupby": ["device"],
                "time_range": "Last hour",
                "show_legend": True,
                "color_scheme": "supersetColors"
            })
        },
        4: {  # Interface Traffic Rates
            "slice_name": "Interface Traffic Rates",
            "viz_type": "echarts_timeseries_line",
            "params": json.dumps({
                "datasource": "5__table",
                "viz_type": "echarts_timeseries_line",
                "x_axis": "time",
                "metrics": [
                    {
                        "expressionType": "SIMPLE",
                        "column": {
                            "column_name": "rate_bps",
                            "type": "DOUBLE"
                        },
                        "aggregate": "AVG",
                        "label": "AVG(rate_bps)"
                    }
                ],
                "groupby": ["interface", "direction"],
                "time_range": "Last 30 minutes",
                "show_legend": True,
                "color_scheme": "supersetColors"
            })
        },
        5: {  # BGP Peer Status
            "slice_name": "BGP Established Peers",
            "viz_type": "big_number_total",
            "params": json.dumps({
                "datasource": "6__table",
                "viz_type": "big_number_total",
                "metric": {
                    "expressionType": "SIMPLE",
                    "column": {
                        "column_name": "established_peers",
                        "type": "DOUBLE"
                    },
                    "aggregate": "MAX",
                    "label": "MAX(established_peers)"
                },
                "time_range": "Last 5 minutes",
                "header_font_size": 0.3
            })
        }
    }
    
    print("Updating charts...")
    print()
    
    for chart_id, config in chart_configs.items():
        print(f"Updating chart {chart_id}: {config['slice_name']}")
        client.update_chart(chart_id, config)
        print()
    
    print("=" * 70)
    print("✓ All charts updated!")
    print("=" * 70)
    print()
    print("Refresh your dashboard at: http://localhost:8088/superset/dashboard/1/")
    print()

if __name__ == "__main__":
    main()
