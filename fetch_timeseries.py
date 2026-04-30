import json
import sys
sys.path.insert(0, 'scripts')
from arduino_collector import ArduinoIoTCollector
from datetime import datetime, timedelta

collector = ArduinoIoTCollector()
collector._get_access_token()
token = collector.access_token

thing_id = '37cd8c67-7ebf-401f-a88e-321c9a285c4a'
property_id = '6436d48a-7cd2-4ca6-8e0b-1573094f8489'

end = datetime.utcnow()
start = end - timedelta(hours=24)

import urllib.request

# Try timeseries endpoint
url = f'https://api2.arduino.cc/iot/v2/things/{thing_id}/properties/{property_id}/timeseries?from={start.isoformat()}Z&to={end.isoformat()}Z&interval=3600'
req = urllib.request.Request(url, headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
try:
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode())
        print("TIMESERIES:")
        print(json.dumps(data, indent=2))
except Exception as e:
    print(f'Error timeseries: {e}')

# Try properties with time range
url2 = f'https://api2.arduino.cc/iot/v2/things/{thing_id}/properties/{property_id}?from={start.isoformat()}Z&to={end.isoformat()}Z'
req2 = urllib.request.Request(url2, headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
try:
    with urllib.request.urlopen(req2) as resp2:
        data2 = json.loads(resp2.read().decode())
        print("\nPROPERTY_RANGE:")
        print(json.dumps(data2, indent=2))
except Exception as e2:
    print(f'Alt error: {e2}')
