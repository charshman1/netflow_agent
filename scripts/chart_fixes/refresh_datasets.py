#!/usr/bin/env python3
"""
Refresh Telemetry Dataset Columns in Superset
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
    
    def refresh_dataset(self, dataset_id):
        """Refresh dataset columns from source"""
        response = self.session.put(
            f"{self.url}/api/v1/dataset/{dataset_id}/refresh"
        )
        
        if response.status_code == 200:
            print(f"✓ Refreshed dataset ID {dataset_id}")
            return True
        else:
            print(f"⚠ Failed to refresh dataset ID {dataset_id}: {response.status_code}")
            return False

def main():
    print("Refreshing dataset columns...")
    client = SupersetClient(SUPERSET_URL, USERNAME, PASSWORD)
    
    dataset_ids = [3, 4, 5, 6]  # cpu_metrics, memory_metrics, interface_traffic, bgp_peers
    
    for ds_id in dataset_ids:
        client.refresh_dataset(ds_id)
    
    print("\n✓ All datasets refreshed!")
    print("Go to Superset and refresh your dashboard to see the data.")

if __name__ == "__main__":
    main()
