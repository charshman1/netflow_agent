# Project Structure

This document describes the organization of the NetFlow Agent project.

## Directory Layout

```
/home/netflow_agent/
├── Core Application Files (root directory)
├── scripts/          - Utility and automation scripts
├── docs/             - Documentation and guides
├── docker/           - Docker configurations
├── test/             - Test and debugging tools
├── config/           - Additional configuration files
└── venv/             - Python virtual environment
```

## Core Application Files (Root Directory)

These are the essential files needed to run the NetFlow agent:

| File | Purpose |
|------|---------|
| `main.py` | Main NetFlow agent application |
| `netflow_parser.py` | NetFlow v9 protocol parser |
| `clickhouse_handler.py` | ClickHouse database interface |
| `geo_asn.py` | GeoIP and ASN enrichment |
| `kafka_handler.py` | Kafka integration (optional) |
| `config.yaml` | Main configuration file |
| `requirements.txt` | Python dependencies |
| `start.sh` | Agent startup script |
| `status.sh` | Status monitoring script |
| `README.md` | Project documentation |

## Scripts Directory

Organized utility scripts for setup, maintenance, and troubleshooting.

### scripts/superset_setup/
Initial Superset integration scripts:
- `setup_clickhouse_telegraf_connection.py` - Connect Superset to ClickHouse
- `setup_sqllab_queries.py` - Configure SQL Lab
- `setup_superset_db.py` - Initialize Superset database

### scripts/chart_fixes/
Chart configuration and troubleshooting:
- `fix_chart_configs.py` - Update chart parameters
- `fix_telemetry_charts.py` - Fix dataset queries
- `refresh_datasets.py` - Refresh metadata
- `recreate_interface_chart.py` - Rebuild interface chart
- `fix_interface_dataset.py` - Fix dataset aggregation
- `fix_interface_raw_data.py` - Update data queries
- `fix_time_column_name.py` - Fix temporal column issues
- `final_fix_interface_chart.py` - Complete interface chart fix
- `fix_chart_no_filter.py` - Configure time filters
- `update_chart_time_column.py` - Update time column config

### scripts/dashboard_creation/
Dashboard automation and creation:
- `create_telemetry_charts.py` - Create standard telemetry charts
- `create_netflow_dashboard.py` - Create NetFlow dashboards
- `create_working_dashboard.py` - Working dashboard template
- `add_timeseries_query.py` - Add time series queries
- `add_traffic_matrix.py` - Add traffic matrix visualization
- `fix_netflow_dashboard.py` - Fix NetFlow dashboard issues

## Documentation Directory

### docs/guides/
Comprehensive setup and integration guides:
- `QUICK_START.md` - Quick reference guide
- `CONFIGURATION.md` - Detailed configuration
- `SUPERSET_CLICKHOUSE_TELEGRAF.md` - Superset integration
- `TELEMETRY_CHARTS_GUIDE.md` - Chart creation guide
- `CHART_FIX_SUMMARY.md` - Troubleshooting charts
- `KAFKA_INTEGRATION.md` - Kafka setup
- `KAFKA_SETUP_SUMMARY.md` - Kafka summary
- `KAFKA_VS_CLICKHOUSE.md` - Architecture comparison
- `grafana-clickhouse-guide.md` - Grafana setup
- `superset-manual-setup.md` - Manual Superset setup

### docs/config_examples/
Example configuration files:
- `cisco_netflow_config.txt` - Cisco NetFlow config
- `CISCO_TEMPLATE_FIX.txt` - Cisco config fixes

## Docker Directory

Docker-related configurations:
- `docker-compose-superset.yml` - Superset Docker Compose
- `Dockerfile.superset` - Superset Docker image
- `superset-init.sh` - Superset initialization
- `superset-guide.sh` - Superset setup guide

## Test Directory

Testing and debugging utilities:
- `test_parser.py` - Test NetFlow parser
- `test_kafka_consumer.py` - Test Kafka consumer
- `show_templates.py` - Display NetFlow templates
- `netflow_sniffer.py` - Packet capture utility

## Config Directory

Additional configuration and setup files:
- `config.yaml.backup` - Configuration backup
- `netflow-agent.service` - Systemd service file
- `setup_geoip.sh` - GeoIP database setup

## Usage Examples

### Running Core Application
```bash
cd /home/netflow_agent
source venv/bin/activate
python main.py
```

### Running Utility Scripts
```bash
# From project root
python3 scripts/superset_setup/setup_clickhouse_telegraf_connection.py
python3 scripts/dashboard_creation/create_telemetry_charts.py
python3 scripts/chart_fixes/refresh_datasets.py
```

### Accessing Documentation
```bash
# View guides
cat docs/guides/QUICK_START.md
cat docs/guides/TELEMETRY_CHARTS_GUIDE.md

# View config examples
cat docs/config_examples/cisco_netflow_config.txt
```

### Testing
```bash
# Run tests
python3 test/test_parser.py
python3 test/show_templates.py
```

## Benefits of This Structure

1. **Clean Root Directory** - Only essential application files in root
2. **Organized Scripts** - Easy to find setup, fix, and creation scripts
3. **Clear Documentation** - All guides in one place
4. **Separation of Concerns** - Docker, tests, configs in dedicated directories
5. **Easy Navigation** - Logical grouping makes finding files intuitive
6. **Maintainability** - Clear structure aids long-term maintenance

## Migration Notes

All scripts maintain their original functionality. The only change is their location.
No code modifications were needed - just file reorganization.

Previous locations are now:
- Root scripts → `scripts/` subdirectories
- Root docs → `docs/guides/`
- Root configs → `docs/config_examples/` or `config/`
- Root docker files → `docker/`
- Root test files → `test/`
