# Arduino IoT Cloud Data Collector
"""
Fetches sensor data from Arduino IoT Cloud using REST API.
Handles OAuth2 authentication and token refresh.

NOTE: Uses direct HTTP requests instead of the official Arduino Python client
due to a bug in the library that causes 405 Method Not Allowed errors.
"""

import json
import os
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from oauthlib.oauth2 import BackendApplicationClient
from requests_oauthlib import OAuth2Session


class ArduinoIoTCollector:
    """Collects data from Arduino IoT Cloud via REST API."""
    
    API_BASE = "https://api2.arduino.cc/iot"
    TOKEN_URL = "https://api2.arduino.cc/iot/v1/clients/token"
    
    def __init__(self, config_path='config/arduino_iot_config.json'):
        """Initialize with config file containing credentials."""
        self.config = self._load_config(config_path)
        self.client_id = self.config['client_id']
        self.client_secret = self.config['client_secret']
        self.thing_ids = self.config['thing_ids']
        self.access_token = None
        self.token_expiry = None
        
    def _load_config(self, path):
        """Load configuration from JSON file."""
        full_path = os.path.join(os.path.dirname(__file__), '..', path)
        if not os.path.exists(full_path):
            raise FileNotFoundError(
                f"Config file not found: {full_path}\n"
                "Please create config/arduino_iot_config.json with your credentials."
            )
        with open(full_path, 'r') as f:
            return json.load(f)
    
    def _get_access_token(self):
        """Fetch OAuth2 access token from Arduino Cloud."""
        try:
            oauth_client = BackendApplicationClient(client_id=self.client_id)
            oauth = OAuth2Session(client=oauth_client)
            
            token = oauth.fetch_token(
                token_url=self.TOKEN_URL,
                client_id=self.client_id,
                client_secret=self.client_secret,
                include_client_id=True,
                audience=self.API_BASE,
            )
            
            self.access_token = token.get("access_token")
            # Token expires in 300 seconds, track expiry
            self.token_expiry = datetime.now() + timedelta(seconds=270)
            return self.access_token
            
        except Exception as e:
            raise Exception(f"Failed to get access token: {str(e)}")
    
    def _ensure_valid_token(self):
        """Check and refresh token if needed."""
        if not self.access_token or datetime.now() >= self.token_expiry:
            self._get_access_token()
    
    def _api_request(self, endpoint):
        """Make an authenticated API request."""
        self._ensure_valid_token()
        
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Accept': 'application/json'
        }
        
        url = f"{self.API_BASE}{endpoint}"
        req = urllib.request.Request(url, headers=headers)
        
        try:
            with urllib.request.urlopen(req) as response:
                return json.loads(response.read().decode())
        except urllib.error.HTTPError as e:
            error_body = e.read().decode()
            raise Exception(f"API request failed: {e.code} - {error_body}")
    
    def get_things(self):
        """List all available Things."""
        return self._api_request('/v2/things')
    
    def get_properties(self, thing_id):
        """Get all properties (variables) for a Thing."""
        return self._api_request(f'/v2/things/{thing_id}/properties')
    
    def get_property(self, thing_id, property_id):
        """Get a specific property with its current value."""
        return self._api_request(f'/v2/things/{thing_id}/properties/{property_id}')
    
    def get_property_data(self, thing_id, property_id, start_time=None, end_time=None):
        """
        Get historical data for a specific property.
        
        Args:
            thing_id: The Thing ID
            property_id: The Property ID
            start_time: Optional start time (datetime)
            end_time: Optional end time (datetime)
            
        Returns:
            dict: Property data including historical values
        """
        endpoint = f'/v2/things/{thing_id}/properties/{property_id}'
        
        # Add time range if provided
        params = []
        if start_time:
            params.append(f'from={start_time.isoformat()}')
        if end_time:
            params.append(f'to={end_time.isoformat()}')
        
        if params:
            endpoint += '?' + '&'.join(params)
        
        return self._api_request(endpoint)
    
    def collect_all_data(self, hours_back=24):
        """
        Collect data from all configured Things.
        
        Args:
            hours_back: How many hours of historical data to fetch
            
        Returns:
            dict: Structured data from all things and properties
        """
        end_time = datetime.now()
        start_time = end_time - timedelta(hours=hours_back)
        
        all_data = {
            'collection_time': end_time.isoformat(),
            'time_range': {
                'start': start_time.isoformat(),
                'end': end_time.isoformat()
            },
            'things': []
        }
        
        for thing_id in self.thing_ids:
            try:
                properties = self.get_properties(thing_id)
                thing_data = {
                    'thing_id': thing_id,
                    'properties': []
                }
                
                for prop in properties:
                    prop_data = {
                        'id': prop.get('id'),
                        'name': prop.get('name'),
                        'type': prop.get('type'),
                        'last_value': prop.get('last_value'),
                        'updated_at': prop.get('value_updated_at'),
                        'variable_name': prop.get('variable_name')
                    }
                    thing_data['properties'].append(prop_data)
                
                all_data['things'].append(thing_data)
                
            except Exception as e:
                thing_data = {
                    'thing_id': thing_id,
                    'error': str(e)
                }
                all_data['things'].append(thing_data)
        
        return all_data
    
    def get_voltage_reading(self, thing_id=None, property_name='TBL3'):
        """
        Get the current voltage reading for a specific Thing.
        
        Args:
            thing_id: Thing ID (uses first configured thing if not specified)
            property_name: Name of the voltage property (default: 'TBL3')
            
        Returns:
            dict: Voltage value and timestamp
        """
        if thing_id is None:
            thing_id = self.thing_ids[0]
        
        properties = self.get_properties(thing_id)
        
        for prop in properties:
            if prop.get('name') == property_name:
                return {
                    'value': prop.get('last_value'),
                    'unit': 'V',
                    'updated_at': prop.get('value_updated_at'),
                    'property_id': prop.get('id'),
                    'thing_name': prop.get('thing_name')
                }
        
        raise Exception(f"Property '{property_name}' not found on thing {thing_id}")


def main():
    """Test the collector."""
    try:
        collector = ArduinoIoTCollector()
        print("✅ Successfully initialized collector")
        
        # Try to list things
        print("\n📡 Fetching things...")
        things = collector.get_things()
        print(f"Found {len(things)} thing(s):")
        for thing in things:
            print(f"  - {thing.get('name')} (ID: {thing.get('id')})")
        
        # Get voltage reading
        print("\n⚡ Getting voltage reading...")
        voltage = collector.get_voltage_reading()
        print(f"  Current voltage: {voltage['value']}{voltage['unit']}")
        print(f"  Last updated: {voltage['updated_at']}")
        
        # Collect all data
        print("\n📊 Collecting all data...")
        data = collector.collect_all_data(hours_back=1)
        print(json.dumps(data, indent=2))
        
    except Exception as e:
        print(f"❌ Error: {e}")
        raise


if __name__ == '__main__':
    main()
