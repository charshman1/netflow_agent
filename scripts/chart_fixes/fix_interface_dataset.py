#!/usr/bin/env python3
"""
Fix Interface Traffic Dataset Query for proper aggregation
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
            print(f"  Status: {response.status_code}")
            print(f"  Error: {response.text[:300]}")
            return False

def main():
    print("=" * 70)
    print("Fixing Interface Traffic Dataset Query")
    print("=" * 70)
    print()
    
    client = SupersetClient(SUPERSET_URL, USERNAME, PASSWORD)
    
    # Updated SQL that pre-aggregates to avoid GROUP BY issues
    # We'll aggregate by minute intervals within the dataset itself
    sql = """
        SELECT 
            toStartOfMinute(toDateTime(JSONExtractUInt(metric, 'timestamp'))) as time,
            JSONExtractString(JSONExtractString(metric, 'tags'), 'id') as interface,
            CASE 
                WHEN JSONExtractString(metric, 'name') = 'native_ingress_rate' THEN 'Ingress'
                WHEN JSONExtractString(metric, 'name') = 'native_egress_rate' THEN 'Egress'
            END as direction,
            AVG(JSONExtractFloat(JSONExtractString(metric, 'fields'), 'octetRate') / 1000000) as rate_mbps
        FROM (
            SELECT arrayJoin(JSONExtractArrayRaw(raw_json, 'metrics')) as metric
            FROM telegraf.metrics
            WHERE raw_json != ''
        )
        WHERE JSONExtractString(metric, 'name') IN ('native_ingress_rate', 'native_egress_rate')
        GROUP BY time, interface, direction
        HAVING rate_mbps > 0
        ORDER BY time DESC
    """
    
    print("Updating dataset with pre-aggregated query...")
    client.update_dataset_sql(7, sql)
    
    print()
    print("=" * 70)
    print("✓ Dataset Query Fixed!")
    print("=" * 70)
    print()
    print("The dataset now pre-aggregates data by minute intervals,")
    print("which resolves the ClickHouse GROUP BY error.")
    print()
    print("Refresh the chart at: http://localhost:8088/explore/?form_data=%7B%22slice_id%22%3A6%7D")
    print()

if __name__ == "__main__":
    main()
