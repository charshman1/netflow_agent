"""
GeoIP and ASN Resolution
Provides IP geolocation and ASN lookup using MaxMind databases
"""

import logging
import maxminddb
from typing import Optional, Dict

logger = logging.getLogger(__name__)


class GeoASNResolver:
    """Resolves GeoIP and ASN information for IP addresses"""
    
    def __init__(self, city_db_path: Optional[str] = None, asn_db_path: Optional[str] = None):
        """
        Initialize GeoIP and ASN databases
        
        Args:
            city_db_path: Path to GeoLite2-City.mmdb
            asn_db_path: Path to GeoLite2-ASN.mmdb
        """
        self.city_reader = None
        self.asn_reader = None
        
        if city_db_path:
            try:
                self.city_reader = maxminddb.open_database(city_db_path)
                logger.info(f"Loaded GeoIP City database: {city_db_path}")
            except Exception as e:
                logger.error(f"Failed to load GeoIP City database: {e}")
        
        if asn_db_path:
            try:
                self.asn_reader = maxminddb.open_database(asn_db_path)
                logger.info(f"Loaded ASN database: {asn_db_path}")
            except Exception as e:
                logger.error(f"Failed to load ASN database: {e}")
    
    def lookup_geo(self, ip_address: str) -> Dict[str, Optional[str]]:
        """
        Lookup geographic information for an IP address
        
        Args:
            ip_address: IP address to lookup
            
        Returns:
            Dictionary with country, city, latitude, longitude
        """
        result = {
            'country': None,
            'city': None,
            'latitude': None,
            'longitude': None,
        }
        
        if not self.city_reader or not ip_address:
            return result
        
        try:
            data = self.city_reader.get(ip_address)
            if data:
                # Extract country
                if 'country' in data and 'iso_code' in data['country']:
                    result['country'] = data['country']['iso_code']
                
                # Extract city
                if 'city' in data and 'names' in data['city']:
                    result['city'] = data['city']['names'].get('en')
                
                # Extract location
                if 'location' in data:
                    result['latitude'] = data['location'].get('latitude')
                    result['longitude'] = data['location'].get('longitude')
                    
        except Exception as e:
            logger.debug(f"GeoIP lookup failed for {ip_address}: {e}")
        
        return result
    
    def lookup_asn(self, ip_address: str) -> Dict[str, Optional[str]]:
        """
        Lookup ASN information for an IP address
        
        Args:
            ip_address: IP address to lookup
            
        Returns:
            Dictionary with asn_number and asn_organization
        """
        result = {
            'asn_number': None,
            'asn_organization': None,
        }
        
        if not self.asn_reader or not ip_address:
            return result
        
        try:
            data = self.asn_reader.get(ip_address)
            if data:
                result['asn_number'] = data.get('autonomous_system_number')
                result['asn_organization'] = data.get('autonomous_system_organization')
                    
        except Exception as e:
            logger.debug(f"ASN lookup failed for {ip_address}: {e}")
        
        return result
    
    def enrich_flow(self, flow: Dict) -> Dict:
        """
        Enrich flow record with GeoIP and ASN information
        
        Args:
            flow: Flow record dictionary
            
        Returns:
            Enriched flow record
        """
        # Enrich source IP
        src_ip = flow.get('ipv4_src_addr')
        if src_ip:
            geo = self.lookup_geo(src_ip)
            flow['src_country'] = geo['country']
            flow['src_city'] = geo['city']
            flow['src_latitude'] = geo['latitude']
            flow['src_longitude'] = geo['longitude']
            
            asn = self.lookup_asn(src_ip)
            flow['src_asn'] = asn['asn_number']
            flow['src_asn_org'] = asn['asn_organization']
        
        # Enrich destination IP
        dst_ip = flow.get('ipv4_dst_addr')
        if dst_ip:
            geo = self.lookup_geo(dst_ip)
            flow['dst_country'] = geo['country']
            flow['dst_city'] = geo['city']
            flow['dst_latitude'] = geo['latitude']
            flow['dst_longitude'] = geo['longitude']
            
            asn = self.lookup_asn(dst_ip)
            flow['dst_asn'] = asn['asn_number']
            flow['dst_asn_org'] = asn['asn_organization']
        
        return flow
    
    def close(self):
        """Close database readers"""
        if self.city_reader:
            self.city_reader.close()
        if self.asn_reader:
            self.asn_reader.close()
