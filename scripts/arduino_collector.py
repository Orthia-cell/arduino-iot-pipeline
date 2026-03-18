# Arduino IoT Cloud Data Collector
"""
Fetches sensor data from Arduino IoT Cloud using official REST API.
Handles OAuth2 authentication and token refresh.
"""

import json
import os
from datetime import datetime, timedelta
from oauthlib.oauth2 import BackendApplicationClient
from requests_oauthlib import OAuth2Session
import iot_api_client as iot
from iot_api_client.rest import ApiException
from iot_api_client.configuration import Configuration

class ArduinoIoTCollector:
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
            token_url = "https://api2.arduino.cc/iot/v1/clients/token"
            
            oauth = OAuth2Session(client=oauth_client)
            token = oauth.fetch_token(
                token_url=token_url,
                client_id=self.client_id,
                client_secret=self.client_secret,
                include_client_id=True,
                audience="https://api2.arduino.cc/iot",
            )
            
            self.access_token = token.get("access_token")
            # Token expires in 300 seconds, track expiry
            self.token_expiry = datetime.now() + timedelta(seconds=270)  # 4.5 min buffer
            return self.access_token
            
        except Exception as e:
            raise Exception(f"Failed to get access token: {str(e)}")
    
    def _ensure_valid_token(self):
        """Check and refresh token if needed."""
        if not self.access_token or datetime.now() >= self.token_expiry:
            self._get_access_token()
    
    def _get_api_client(self):
        """Get configured API client."""
        self._ensure_valid_token()
        client_config = Configuration(host="https://api2.arduino.cc/iot")
        client_config.access_token = self.access_token
        return iot.ApiClient(client_config)
    
    def get_things(self):
        """List all available Things."""
        try:
            client = self._get_api_client()
            api = iot.ThingsV2Api(client)
            things = api.things_v2_list()
            return things
        except ApiException as e:
            raise Exception(f"Failed to list things: {str(e)}")
    
    def get_properties(self, thing_id):
        """Get all properties (variables) for a Thing."""
        try:
            client = self._get_api_client()
            api = iot.PropertiesV2Api(client)
            properties = api.properties_v2_list(thing_id)
            return properties
        except ApiException as e:
            raise Exception(f"Failed to get properties for thing {thing_id}: {str(e)}")
    
    def get_property_data(self, thing_id, property_id, start_time=None, end_time=None):
        """
        Get historical data for a specific property.
        
        Args:
            thing_id: The Thing ID
            property_id: The Property ID
            start_time: Optional start time (datetime)
            end_time: Optional end time (datetime)
        """
        try:
            client = self._get_api_client()
            api = iot.PropertiesV2Api(client)
            
            # Convert times to ISO format if provided
            start = start_time.isoformat() if start_time else None
            end = end_time.isoformat() if end_time else None
            
            data = api.properties_v2_show(
                thing_id, 
                property_id,
                _from=start,
                to=end
            )
            return data
        except ApiException as e:
            raise Exception(f"Failed to get data for property {property_id}: {str(e)}")
    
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
                        'id': prop.id,
                        'name': prop.name,
                        'type': prop.type,
                        'last_value': prop.last_value,
                        'updated_at': prop.updated_at.isoformat() if prop.updated_at else None,
                        'variable_name': prop.variable_name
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


def main():
    """Test the collector."""
    try:
        collector = ArduinoIoTCollector()
        print("Successfully initialized collector")
        
        # Try to list things
        print("\nFetching things...")
        things = collector.get_things()
        for thing in things:
            print(f"  - {thing.name} (ID: {thing.id})")
        
        # Collect data
        print("\nCollecting data from configured things...")
        data = collector.collect_all_data(hours_back=1)
        print(json.dumps(data, indent=2))
        
    except Exception as e:
        print(f"Error: {e}")
        raise


if __name__ == '__main__':
    main()
