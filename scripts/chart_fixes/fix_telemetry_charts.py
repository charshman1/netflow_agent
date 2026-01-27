#!/usr/bin/env python3
"""
Fix Telemetry Charts - Update dataset queries to handle correct JSON structure
"""
import requests
import json
import sys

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
    
    def get_dataset_by_name(self, name):
        """Get dataset by table name"""
        response = self.session.get(
            f"{self.url}/api/v1/dataset/?q=(filters:!((col:table_name,opr:eq,value:'{name}')))"
        )
        if response.status_code == 200:
            result = response.json().get("result", [])
            if result:
                return result[0]
        return None
    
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
            print(f"  Error: {response.text[:200]}")
            return False

def main():
    print("=" * 70)
    print("Fixing Telemetry Chart Dataset Queries")
    print("=" * 70)
    print()
    
    client = SupersetClient(SUPERSET_URL, USERNAME, PASSWORD)
    
    # Updated SQL queries that work with the actual JSON structure
    # The JSON has a "metrics" array at the top level
    datasets_to_fix = {
        "cpu_metrics": """
            SELECT 
                toDateTime(JSONExtractUInt(metric, 'timestamp')) as time,
                JSONExtractString(JSONExtractString(metric, 'tags'), 'source') as device,
                JSONExtractFloat(JSONExtractString(metric, 'fields'), 'used') as cpu_used
            FROM (
                SELECT arrayJoin(JSONExtractArrayRaw(raw_json, 'metrics')) as metric
                FROM telegraf.metrics
                WHERE raw_json != ''
            )
            WHERE JSONExtractString(metric, 'name') = 'native_cpu_load'
            AND cpu_used > 0
            ORDER BY time DESC
        """,
        
        "memory_metrics": """
            SELECT 
                toDateTime(JSONExtractUInt(metric, 'timestamp')) as time,
                JSONExtractString(JSONExtractString(metric, 'tags'), 'source') as device,
                JSONExtractFloat(JSONExtractString(metric, 'fields'), 'used') as mem_used,
                JSONExtractFloat(JSONExtractString(metric, 'fields'), 'total') as mem_total
            FROM (
                SELECT arrayJoin(JSONExtractArrayRaw(raw_json, 'metrics')) as metric
                FROM telegraf.metrics
                WHERE raw_json != ''
            )
            WHERE JSONExtractString(metric, 'name') = 'native_mem_usage'
            ORDER BY time DESC
        """,
        
        "interface_traffic": """
            SELECT 
                toDateTime(JSONExtractUInt(metric, 'timestamp')) as time,
                JSONExtractString(JSONExtractString(metric, 'tags'), 'id') as interface,
                JSONExtractFloat(JSONExtractString(metric, 'fields'), 'octets') as bytes,
                JSONExtractFloat(JSONExtractString(metric, 'fields'), 'octetRate') as rate_bps,
                JSONExtractString(metric, 'name') as direction
            FROM (
                SELECT arrayJoin(JSONExtractArrayRaw(raw_json, 'metrics')) as metric
                FROM telegraf.metrics
                WHERE raw_json != ''
            )
            WHERE JSONExtractString(metric, 'name') IN ('native_ingress_rate', 'native_egress_rate')
            AND rate_bps > 0
            ORDER BY time DESC
        """,
        
        "bgp_peers": """
            SELECT 
                toDateTime(JSONExtractUInt(metric, 'timestamp')) as time,
                JSONExtractString(JSONExtractString(metric, 'tags'), 'source') as device,
                JSONExtractFloat(JSONExtractString(metric, 'fields'), 'numEstPeers') as established_peers
            FROM (
                SELECT arrayJoin(JSONExtractArrayRaw(raw_json, 'metrics')) as metric
                FROM telegraf.metrics
                WHERE raw_json != ''
            )
            WHERE JSONExtractString(metric, 'name') = 'native_bgp_established_peers'
            ORDER BY time DESC
        """
    }
    
    print("Updating datasets...")
    print()
    
    for name, sql in datasets_to_fix.items():
        dataset = client.get_dataset_by_name(name)
        if dataset:
            dataset_id = dataset.get("id")
            print(f"Found dataset: {name} (ID: {dataset_id})")
            client.update_dataset_sql(dataset_id, sql)
        else:
            print(f"⚠ Dataset not found: {name}")
        print()
    
    print("=" * 70)
    print("✓ Update Complete!")
    print("=" * 70)
    print()
    print("Refresh your Superset dashboard at: http://localhost:8088")
    print("The charts should now display data correctly.")
    print()

if __name__ == "__main__":
    main()
