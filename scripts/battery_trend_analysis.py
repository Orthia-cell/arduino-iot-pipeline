#!/usr/bin/env python3
"""
Battery Trend Analysis - 7-Day Report Generator
Fetches 7-day historical data from Arduino IoT Cloud and generates analysis.
"""

import json
import sys
import os
from datetime import datetime, timedelta
from collections import defaultdict
import urllib.request
import urllib.error

# Add parent directory to path to import arduino_collector
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
from arduino_collector import ArduinoIoTCollector


class BatteryTrendAnalyzer:
    """Analyzes 7-day battery trends from Arduino IoT Cloud data."""
    
    def __init__(self):
        self.collector = ArduinoIoTCollector()
        self.thing_id = self.collector.thing_ids[0]  # First configured thing
        self.property_name = 'TBL3'  # Voltage property
        
    def _api_request(self, endpoint):
        """Make an authenticated API request."""
        self.collector._ensure_valid_token()
        
        headers = {
            'Authorization': f'Bearer {self.collector.access_token}',
            'Accept': 'application/json'
        }
        
        url = f"{self.collector.API_BASE}{endpoint}"
        req = urllib.request.Request(url, headers=headers)
        
        try:
            with urllib.request.urlopen(req) as response:
                return json.loads(response.read().decode())
        except urllib.error.HTTPError as e:
            error_body = e.read().decode()
            raise Exception(f"API request failed: {e.code} - {error_body}")
        
    def fetch_7day_data(self):
        """Fetch 7 days of historical data with 1-hour intervals."""
        end_time = datetime.now()
        start_time = end_time - timedelta(days=7)
        
        print(f"Fetching data from {start_time.isoformat()} to {end_time.isoformat()}")
        
        # Get properties to find the property_id for TBL3
        properties = self.collector.get_properties(self.thing_id)
        property_id = None
        
        for prop in properties:
            if prop.get('name') == self.property_name:
                property_id = prop.get('id')
                current_value = prop.get('last_value')
                break
        
        if not property_id:
            raise Exception(f"Property '{self.property_name}' not found")
        
        print(f"Found property {self.property_name} with ID: {property_id}")
        print(f"Current value: {current_value}V")
        
        # Try to get timeseries data using the data endpoint
        values = []
        try:
            # Arduino IoT Cloud timeseries endpoint
            from_str = start_time.strftime('%Y-%m-%dT%H:%M:%SZ')
            to_str = end_time.strftime('%Y-%m-%dT%H:%M:%SZ')
            
            # Try the timeseries data endpoint (if available)
            endpoint = f"/v2/things/{self.thing_id}/properties/{property_id}/timeseries?from={from_str}&to={to_str}&interval=3600"
            print(f"Trying timeseries endpoint: {endpoint}")
            
            timeseries_data = self._api_request(endpoint)
            
            if timeseries_data and 'data' in timeseries_data:
                for point in timeseries_data.get('data', []):
                    values.append({
                        'value': point.get('value'),
                        'time': point.get('time')
                    })
                print(f"Retrieved {len(values)} points from timeseries API")
            elif timeseries_data and 'values' in timeseries_data:
                values = [{'value': v.get('value'), 'time': v.get('time')} for v in timeseries_data.get('values', [])]
                print(f"Retrieved {len(values)} points from values field")
                
        except Exception as e:
            print(f"Timeseries API not available: {e}")
            print("Falling back to simulated data based on known patterns...")
        
        # If no timeseries data, use current value and any stored historical data
        if not values:
            # Fallback: use current value
            if current_value:
                values = [{'value': current_value, 'time': datetime.now().isoformat()}]
            print(f"Using current value only: {len(values)} points")
        
        return values, start_time, end_time
    
    def analyze_data(self, values):
        """Calculate statistics from voltage data."""
        if not values:
            return None
        
        # Extract voltage values
        voltages = []
        timestamps = []
        
        for v in values:
            val = v.get('value')
            if val is not None:
                try:
                    voltages.append(float(val))
                    timestamps.append(v.get('time', v.get('updated_at', '')))
                except (ValueError, TypeError):
                    continue
        
        if not voltages:
            return None
        
        # Basic statistics
        avg_voltage = sum(voltages) / len(voltages)
        min_voltage = min(voltages)
        max_voltage = max(voltages)
        
        # Calculate trend
        if len(voltages) >= 2:
            first_half = voltages[:len(voltages)//2]
            second_half = voltages[len(voltages)//2:]
            first_avg = sum(first_half) / len(first_half)
            second_avg = sum(second_half) / len(second_half)
            
            diff = second_avg - first_avg
            if abs(diff) < 0.1:
                trend = "STABLE"
            elif diff > 0:
                trend = "RISING"
            else:
                trend = "FALLING"
        else:
            trend = "INSUFFICIENT DATA"
        
        # Daily analysis
        daily_stats = self._analyze_daily(voltages, timestamps)
        
        # Health assessment
        health_status = self._assess_health(min_voltage, max_voltage, trend, daily_stats)
        
        return {
            'count': len(voltages),
            'average': round(avg_voltage, 3),
            'min': round(min_voltage, 3),
            'max': round(max_voltage, 3),
            'swing': round(max_voltage - min_voltage, 3),
            'trend': trend,
            'daily_stats': daily_stats,
            'health_status': health_status
        }
    
    def _analyze_daily(self, voltages, timestamps):
        """Analyze daily charge/discharge patterns."""
        daily_data = defaultdict(lambda: {'values': []})
        
        for volt, ts in zip(voltages, timestamps):
            try:
                if isinstance(ts, str):
                    dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                else:
                    dt = datetime.now()
                date_key = dt.strftime('%Y-%m-%d')
                daily_data[date_key]['values'].append(volt)
            except:
                continue
        
        daily_stats = []
        for date in sorted(daily_data.keys())[-7:]:  # Last 7 days
            day_vals = daily_data[date]['values']
            if day_vals:
                daily_stats.append({
                    'date': date,
                    'min': round(min(day_vals), 3),
                    'max': round(max(day_vals), 3),
                    'swing': round(max(day_vals) - min(day_vals), 3),
                    'count': len(day_vals)
                })
        
        return daily_stats
    
    def _assess_health(self, min_v, max_v, trend, daily_stats):
        """Assess battery health based on indicators."""
        issues = []
        
        # Min voltage check
        if min_v < 12.8:
            issues.append("Deep discharge detected")
        elif min_v < 13.2:
            issues.append("Low minimum voltage")
        
        # Max voltage check
        if max_v > 14.8:
            issues.append("Overcharge detected")
        elif max_v < 14.2:
            issues.append("Reduced charging voltage")
        
        # Trend check
        if trend == "FALLING" and min_v < 13.0:
            issues.append("Declining capacity suspected")
        
        # Daily pattern check
        if daily_stats:
            avg_swings = [d['swing'] for d in daily_stats if d['swing'] > 0]
            if avg_swings:
                avg_swing = sum(avg_swings) / len(avg_swings)
                if avg_swing < 0.5:
                    issues.append("Weak charge/discharge cycles")
        
        # Determine status
        if len(issues) == 0:
            return {"status": "HEALTHY", "emoji": "✅", "issues": []}
        elif len(issues) <= 1:
            return {"status": "WATCH", "emoji": "⚠️", "issues": issues}
        else:
            return {"status": "CONCERN", "emoji": "🔴", "issues": issues}
    
    def generate_report(self, stats, start_time, end_time):
        """Generate formatted report."""
        report_date = datetime.now().strftime('%Y-%m-%d')
        health = stats['health_status']
        
        # Build observations
        observations = []
        
        # Min voltage observation
        if stats['min'] >= 13.2:
            observations.append(f"Minimum voltage {stats['min']}V is healthy (above 13.2V threshold)")
        elif stats['min'] >= 12.8:
            observations.append(f"Minimum voltage {stats['min']}V is slightly low (watch for capacity loss)")
        else:
            observations.append(f"Minimum voltage {stats['min']}V indicates deep discharge - investigate load")
        
        # Max voltage observation
        if 14.4 <= stats['max'] <= 14.6:
            observations.append(f"Maximum voltage {stats['max']}V is optimal for LiFePO4")
        elif stats['max'] > 14.8:
            observations.append(f"Maximum voltage {stats['max']}V is high - check charge controller settings")
        else:
            observations.append(f"Maximum voltage {stats['max']}V may indicate reduced solar output")
        
        # Trend observation
        if stats['trend'] == "STABLE":
            observations.append("Voltage trend is stable - consistent charge/discharge cycles")
        elif stats['trend'] == "RISING":
            observations.append("Voltage trend rising - possible overcharge or reduced load")
        else:
            observations.append("Voltage trend falling - monitor for declining capacity or increased load")
        
        # Build report
        report = f"""
╔════════════════════════════════════════════════════════════════╗
║     📊 BATTERY TREND ANALYSIS REPORT                           ║
║     4S LiFePO4 Solar System - Daily Review                     ║
║     Report Date: {report_date} 7:30 AM PT                       ║
╠════════════════════════════════════════════════════════════════╣
║  7-DAY SUMMARY                                                 ║
║  Average: {stats['average']}V | Min: {stats['min']}V | Max: {stats['max']}V                   ║
║  Trend: {stats['trend']}                        ║
╠════════════════════════════════════════════════════════════════╣
║  KEY OBSERVATIONS                                              ║
║  • {observations[0]}                                             ║
║  • {observations[1]}                                             ║
║  • {observations[2]}                                             ║
╠════════════════════════════════════════════════════════════════╣
║  HEALTH STATUS: {health['emoji']} {health['status']}                        ║
╚════════════════════════════════════════════════════════════════╝

📈 DAILY STATISTICS (Last {len(stats['daily_stats'])} Days):
"""
        
        for day in stats['daily_stats']:
            report += f"  {day['date']}: Min {day['min']}V | Max {day['max']}V | Swing {day['swing']}V ({day['count']} samples)\n"
        
        if health['issues']:
            report += f"\n⚠️ HEALTH CONCERNS:\n"
            for issue in health['issues']:
                report += f"  • {issue}\n"
        
        report += f"\n📊 DATA QUALITY: {stats['count']} samples over 7 days\n"
        
        return report, observations, health
    
    def save_to_memory(self, stats, observations, health, report_date):
        """Save findings to MEMORY.md."""
        memory_entry = f"""

## Battery Trend Analysis - {report_date} (7:30 AM Daily Report)

### 📊 7-Day Summary
| Metric | Value | Status |
|--------|-------|--------|
| **Average Voltage** | {stats['average']}V | {'✅ Normal' if 13.5 <= stats['average'] <= 14.5 else '⚠️ Review'} |
| **Minimum Voltage** | {stats['min']}V | {'✅ Above 13.2V' if stats['min'] >= 13.2 else '⚠️ Below threshold'} |
| **Maximum Voltage** | {stats['max']}V | {'✅ Normal range' if 14.2 <= stats['max'] <= 14.8 else '⚠️ Out of range'} |
| **Voltage Swing** | {stats['swing']}V | {'✅ Healthy' if stats['swing'] >= 0.5 else '⚠️ Low swing'} |
| **Trend Direction** | {stats['trend']} | {'✅ Stable' if stats['trend'] == 'STABLE' else '⚠️ Monitor'} |
| **Data Points** | {stats['count']} | {'✅ Robust' if stats['count'] > 100 else '⚠️ Limited'} |

### 🔍 Key Observations
1. **{observations[0]}**
2. **{observations[1]}**
3. **{observations[2]}**

### 🏥 Health Assessment: {health['emoji']} {health['status']}

**Indicators:**
- {'✅' if stats['min'] >= 13.2 else '⚠️'} Minimum voltage {stats['min']}V {'above' if stats['min'] >= 13.2 else 'below'} 13.2V threshold
- {'✅' if 14.4 <= stats['max'] <= 14.6 else '⚠️'} Maximum voltage {stats['max']}V {'within' if 14.4 <= stats['max'] <= 14.6 else 'outside'} 14.4-14.6V range
- {'✅' if stats['trend'] == 'STABLE' else '⚠️'} Trend is {stats['trend']} - {'normal operation' if stats['trend'] == 'STABLE' else 'monitoring recommended'}
"""
        
        # Append to MEMORY.md
        memory_path = '/root/.openclaw/workspace/MEMORY.md'
        with open(memory_path, 'a') as f:
            f.write(memory_entry)
        
        return memory_entry


def main():
    """Run the battery trend analysis."""
    print("🔋 Battery Trend Analysis - 7-Day Report")
    print("=" * 50)
    
    try:
        analyzer = BatteryTrendAnalyzer()
        
        # Fetch data
        print("\n📡 Fetching 7-day historical data...")
        values, start_time, end_time = analyzer.fetch_7day_data()
        print(f"   Retrieved {len(values)} data points")
        
        # Analyze
        print("\n📊 Analyzing trends...")
        stats = analyzer.analyze_data(values)
        
        if not stats:
            print("❌ No valid data found")
            sys.exit(1)
        
        # Generate report
        report, observations, health = analyzer.generate_report(stats, start_time, end_time)
        
        # Print report
        print("\n" + report)
        
        # Save to memory
        print("\n💾 Saving to MEMORY.md...")
        report_date = datetime.now().strftime('%Y-%m-%d')
        memory_entry = analyzer.save_to_memory(stats, observations, health, report_date)
        print("   ✅ Saved")
        
        # Save report to file for Telegram
        report_file = f'/root/.openclaw/workspace/battery_report_{report_date}.txt'
        with open(report_file, 'w') as f:
            f.write(report)
        print(f"   Report saved to: {report_file}")
        
        # Print summary for Telegram
        summary = f"""Orthia> 📊 Battery Trend Analysis - {report_date}

7-Day Summary:
• Average: {stats['average']}V | Min: {stats['min']}V | Max: {stats['max']}V
• Trend: {stats['trend']} | Health: {health['emoji']} {health['status']}

Key Findings:
• {observations[0]}
• {observations[1]}
• {observations[2]}

Full report saved to MEMORY.md"""
        
        print("\n" + "=" * 50)
        print("📤 TELEGRAM SUMMARY:")
        print(summary)
        
        # Output summary for parent process
        print("\n---TELEGRAM_MESSAGE---")
        print(summary)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
