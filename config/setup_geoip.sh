#!/bin/bash
# GeoIP Database Setup Script
# MaxMind requires a free account and license key to download GeoLite2 databases

echo "=== GeoIP Database Setup ==="
echo ""
echo "MaxMind GeoLite2 databases require a free account and license key."
echo "Visit: https://dev.maxmind.com/geoip/geolite2-free-geolocation-data"
echo ""
echo "Steps:"
echo "1. Sign up for a free MaxMind account"
echo "2. Generate a license key"
echo "3. Download GeoLite2-City.mmdb and GeoLite2-ASN.mmdb"
echo "4. Place them in /usr/share/GeoIP/"
echo ""
echo "Alternative: Use geoipupdate tool"
echo ""

read -p "Do you have a MaxMind license key? (y/n): " has_key

if [ "$has_key" = "y" ]; then
    read -p "Enter your Account ID: " account_id
    read -p "Enter your License Key: " license_key
    
    echo ""
    echo "Installing geoipupdate..."
    
    # Install geoipupdate
    if command -v apt-get &> /dev/null; then
        sudo apt-get update
        sudo apt-get install -y geoipupdate
    elif command -v yum &> /dev/null; then
        sudo yum install -y geoipupdate
    else
        echo "Please install geoipupdate manually"
        exit 1
    fi
    
    # Configure geoipupdate
    sudo tee /etc/GeoIP.conf > /dev/null <<EOF
AccountID $account_id
LicenseKey $license_key
EditionIDs GeoLite2-City GeoLite2-ASN
DatabaseDirectory /usr/share/GeoIP
EOF
    
    echo "Downloading databases..."
    sudo geoipupdate
    
    echo ""
    echo "Done! Databases installed at:"
    ls -lh /usr/share/GeoIP/*.mmdb
    
else
    echo ""
    echo "Please follow these steps:"
    echo ""
    echo "1. Go to https://www.maxmind.com/en/geolite2/signup"
    echo "2. Create a free account"
    echo "3. Log in and go to 'My License Key' section"
    echo "4. Generate a new license key"
    echo "5. Download the databases manually or run this script again"
    echo ""
    echo "Manual download links (requires login):"
    echo "- GeoLite2 City: https://download.maxmind.com/app/geoip_download?edition_id=GeoLite2-City&suffix=tar.gz"
    echo "- GeoLite2 ASN: https://download.maxmind.com/app/geoip_download?edition_id=GeoLite2-ASN&suffix=tar.gz"
    echo ""
    echo "After downloading, extract and move .mmdb files to /usr/share/GeoIP/"
fi
