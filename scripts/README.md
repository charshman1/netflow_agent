# Scripts Directory

Utility and setup scripts for the NetFlow agent and Superset integration.

## Directory Structure

### superset_setup/
Initial setup and configuration scripts for Apache Superset integration:
- Database connection setup
- SQL Lab configuration
- Initial dataset creation

### chart_fixes/
Scripts for fixing and updating chart configurations:
- Chart parameter updates
- Dataset query modifications
- Troubleshooting utilities

### dashboard_creation/
Scripts for creating and managing dashboards:
- Automated dashboard creation
- Chart generation
- Dashboard templates

## Core Application Files (in root)
- `main.py` - Main NetFlow agent application
- `netflow_parser.py` - NetFlow v9 packet parser
- `clickhouse_handler.py` - ClickHouse database interface
- `geo_asn.py` - GeoIP/ASN enrichment
- `kafka_handler.py` - Kafka integration (optional)
- `config.yaml` - Main configuration file
- `requirements.txt` - Python dependencies
- `start.sh` - Agent start script
- `status.sh` - Status monitoring script

## Usage

All scripts can be run from the project root:
```bash
python3 scripts/superset_setup/setup_clickhouse_telegraf_connection.py
python3 scripts/chart_fixes/fix_chart_configs.py
```
