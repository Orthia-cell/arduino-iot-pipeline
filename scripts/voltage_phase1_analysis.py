#!/usr/bin/env python3
"""
Phase 1: Exploratory Statistical Analysis of Battery Voltage Data

This script performs comprehensive statistical analysis on voltage data from
Arduino IoT Cloud. It works with either:
- Historical data from API (if available)
- CSV log files
- Simulated data for demonstration

Author: Orthia
Date: March 30, 2026
"""

import json
import csv
import os
import sys
import urllib.request
from datetime import datetime, timedelta
from collections import defaultdict
import statistics

# Try to import optional dependencies
HAS_NUMPY = False
HAS_SCIPY = False
HAS_MATPLOTLIB = False

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    print("Note: numpy not available, using basic statistics")

try:
    from scipy import stats
    HAS_SCIPY = True
except ImportError:
    print("Note: scipy not available, skipping distribution tests")

try:
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    HAS_MATPLOTLIB = True
except ImportError:
    print("Note: matplotlib not available, generating text reports only")


class VoltageAnalyzer:
    """Statistical analyzer for battery voltage data."""
    
    def __init__(self, data=None):
        """Initialize with voltage data."""
        self.raw_data = data or []
        self.voltages = []
        self.timestamps = []
        self.daily_stats = {}
        
        if self.raw_data:
            self._parse_data()
    
    def _parse_data(self):
        """Parse raw data into voltages and timestamps."""
        for record in self.raw_data:
            if isinstance(record, dict):
                voltage = record.get('voltage') or record.get('value') or record.get('last_value')
                timestamp = record.get('timestamp') or record.get('time') or record.get('created_at')
            else:
                continue
            
            if voltage is not None:
                try:
                    self.voltages.append(float(voltage))
                    if timestamp:
                        self.timestamps.append(timestamp)
                except (ValueError, TypeError):
                    continue
        
        print(f"Parsed {len(self.voltages)} voltage readings")
    
    def load_from_csv(self, filepath):
        """Load data from CSV file."""
        print(f"Loading data from {filepath}...")
        data = []
        with open(filepath, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    voltage = float(row.get('current_voltage', row.get('voltage', 0)))
                    timestamp = row.get('timestamp', '')
                    data.append({
                        'voltage': voltage,
                        'timestamp': timestamp
                    })
                except (ValueError, KeyError):
                    continue
        
        self.raw_data = data
        self._parse_data()
        return len(self.voltages)
    
    def fetch_from_api(self, config_path='config/arduino_iot_config.json'):
        """Fetch current data from Arduino IoT Cloud API."""
        print("Fetching data from Arduino IoT Cloud API...")
        
        # Load config
        full_path = os.path.join(os.path.dirname(__file__), '..', config_path)
        with open(full_path) as f:
            config = json.load(f)
        
        # Get OAuth token
        try:
            from oauthlib.oauth2 import BackendApplicationClient
            from requests_oauthlib import OAuth2Session
            
            client = BackendApplicationClient(client_id=config['client_id'])
            oauth = OAuth2Session(client=client)
            token = oauth.fetch_token(
                token_url='https://api2.arduino.cc/iot/v1/clients/token',
                client_id=config['client_id'],
                client_secret=config['client_secret'],
                include_client_id=True,
                audience='https://api2.arduino.cc/iot'
            )
            access_token = token.get('access_token')
        except Exception as e:
            print(f"Failed to get API token: {e}")
            return 0
        
        # Fetch current property value
        thing_id = config['thing_ids'][0]
        headers = {'Authorization': f'Bearer {access_token}', 'Accept': 'application/json'}
        
        try:
            # Get properties
            url = f'https://api2.arduino.cc/iot/v2/things/{thing_id}/properties'
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req) as response:
                properties = json.loads(response.read().decode())
                
                for prop in properties:
                    if prop.get('name') == 'TBL3':
                        self.voltages.append(float(prop.get('last_value', 0)))
                        self.timestamps.append(prop.get('value_updated_at', datetime.now().isoformat()))
                        print(f"  Current voltage: {self.voltages[-1]}V")
                        break
        except Exception as e:
            print(f"API fetch failed: {e}")
        
        return len(self.voltages)
    
    def generate_sample_data(self, n_samples=168):  # 1 week of hourly data
        """Generate synthetic voltage data for demonstration."""
        print(f"Generating {n_samples} sample data points for demonstration...")
        
        np.random.seed(42) if HAS_NUMPY else None
        
        base_voltage = 13.8
        data = []
        now = datetime.now()
        
        for i in range(n_samples):
            # Simulate daily solar charge/discharge cycle
            hour = (now - timedelta(hours=n_samples-i)).hour
            
            # Solar charging during day (6am-6pm)
            if 6 <= hour <= 18:
                # Charging phase - voltage rises toward 14.4V
                phase = (hour - 6) / 12  # 0 to 1 through the day
                target = 14.4 + 0.1 * np.sin(phase * np.pi) if HAS_NUMPY else 14.4
                noise = np.random.normal(0, 0.05) if HAS_NUMPY else (hash(i) % 100 - 50) / 1000
            else:
                # Discharging phase - voltage falls toward 13.2V
                target = 13.2 + 0.3 * np.random.random() if HAS_NUMPY else 13.2
                noise = np.random.normal(0, 0.03) if HAS_NUMPY else (hash(i) % 60 - 30) / 1000
            
            if HAS_NUMPY:
                voltage = target + noise
            else:
                voltage = target + noise
            
            timestamp = (now - timedelta(hours=n_samples-i)).isoformat()
            
            data.append({
                'voltage': round(voltage, 3),
                'timestamp': timestamp
            })
            
            self.voltages.append(voltage)
            self.timestamps.append(timestamp)
        
        self.raw_data = data
        print(f"  Generated {len(self.voltages)} sample readings")
        print(f"  Range: {min(self.voltages):.3f}V - {max(self.voltages):.3f}V")
        return len(self.voltages)
    
    # ==================== DESCRIPTIVE STATISTICS ====================
    
    def descriptive_statistics(self):
        """Calculate comprehensive descriptive statistics."""
        if not self.voltages:
            print("No data available for analysis")
            return {}
        
        print("\n" + "="*60)
        print("DESCRIPTIVE STATISTICS")
        print("="*60)
        
        n = len(self.voltages)
        
        if HAS_NUMPY:
            stats_dict = {
                'count': n,
                'mean': float(np.mean(self.voltages)),
                'median': float(np.median(self.voltages)),
                'std': float(np.std(self.voltages, ddof=1)),
                'variance': float(np.var(self.voltages, ddof=1)),
                'min': float(np.min(self.voltages)),
                'max': float(np.max(self.voltages)),
                'range': float(np.max(self.voltages) - np.min(self.voltages)),
                'q1': float(np.percentile(self.voltages, 25)),
                'q3': float(np.percentile(self.voltages, 75)),
                'iqr': float(np.percentile(self.voltages, 75) - np.percentile(self.voltages, 25)),
                'skewness': float(stats.skew(self.voltages)) if HAS_SCIPY else 0,
                'kurtosis': float(stats.kurtosis(self.voltages)) if HAS_SCIPY else 0,
            }
        else:
            stats_dict = {
                'count': n,
                'mean': statistics.mean(self.voltages),
                'median': statistics.median(self.voltages),
                'std': statistics.stdev(self.voltages) if n > 1 else 0,
                'variance': statistics.variance(self.voltages) if n > 1 else 0,
                'min': min(self.voltages),
                'max': max(self.voltages),
                'range': max(self.voltages) - min(self.voltages),
                'q1': sorted(self.voltages)[n//4] if n > 3 else self.voltages[0],
                'q3': sorted(self.voltages)[3*n//4] if n > 3 else self.voltages[-1],
                'iqr': 0,
                'skewness': 0,
                'kurtosis': 0,
            }
            stats_dict['iqr'] = stats_dict['q3'] - stats_dict['q1']
        
        # Coefficient of variation
        stats_dict['cv'] = (stats_dict['std'] / stats_dict['mean'] * 100) if stats_dict['mean'] != 0 else 0
        
        # Print formatted results
        print(f"\nCentral Tendency:")
        print(f"  Mean:        {stats_dict['mean']:.4f} V")
        print(f"  Median:      {stats_dict['median']:.4f} V")
        print(f"  Mode:        {self._calculate_mode():.4f} V")
        
        print(f"\nDispersion:")
        print(f"  Std Dev:     {stats_dict['std']:.4f} V")
        print(f"  Variance:    {stats_dict['variance']:.6f} V²")
        print(f"  CV:          {stats_dict['cv']:.2f}%")
        print(f"  Range:       {stats_dict['range']:.4f} V")
        print(f"  IQR:         {stats_dict['iqr']:.4f} V")
        
        print(f"\nDistribution Shape:")
        print(f"  Skewness:    {stats_dict['skewness']:.4f}")
        print(f"  Kurtosis:    {stats_dict['kurtosis']:.4f}")
        
        print(f"\nQuartiles:")
        print(f"  Min:         {stats_dict['min']:.4f} V")
        print(f"  Q1 (25%):    {stats_dict['q1']:.4f} V")
        print(f"  Q2 (50%):    {stats_dict['median']:.4f} V")
        print(f"  Q3 (75%):    {stats_dict['q3']:.4f} V")
        print(f"  Max:         {stats_dict['max']:.4f} V")
        
        return stats_dict
    
    def _calculate_mode(self):
        """Calculate mode (most frequent value)."""
        if not self.voltages:
            return 0
        
        # Round to 2 decimal places for mode calculation
        rounded = [round(v, 2) for v in self.voltages]
        frequency = defaultdict(int)
        for v in rounded:
            frequency[v] += 1
        
        return max(frequency.items(), key=lambda x: x[1])[0]
    
    def daily_aggregation(self):
        """Aggregate statistics by day."""
        if not self.timestamps or not self.voltages:
            return {}
        
        print("\n" + "="*60)
        print("DAILY AGGREGATION")
        print("="*60)
        
        daily_data = defaultdict(list)
        
        for ts, voltage in zip(self.timestamps, self.voltages):
            try:
                if isinstance(ts, str):
                    # Extract date part
                    date_key = ts[:10]  # YYYY-MM-DD
                else:
                    date_key = str(ts)[:10]
                daily_data[date_key].append(voltage)
            except:
                continue
        
        print(f"\nData available for {len(daily_data)} days:")
        print("-" * 60)
        print(f"{'Date':<12} {'Count':>6} {'Mean':>8} {'Min':>8} {'Max':>8} {'Std':>8}")
        print("-" * 60)
        
        for date in sorted(daily_data.keys()):
            values = daily_data[date]
            n = len(values)
            mean_v = sum(values) / n
            min_v = min(values)
            max_v = max(values)
            
            if n > 1:
                variance = sum((x - mean_v) ** 2 for x in values) / (n - 1)
                std_v = variance ** 0.5
            else:
                std_v = 0
            
            self.daily_stats[date] = {
                'count': n,
                'mean': mean_v,
                'min': min_v,
                'max': max_v,
                'std': std_v
            }
            
            print(f"{date:<12} {n:>6} {mean_v:>8.3f} {min_v:>8.3f} {max_v:>8.3f} {std_v:>8.3f}")
        
        return self.daily_stats
    
    def detect_outliers(self, method='iqr', threshold=3):
        """Detect outliers using various methods."""
        if not self.voltages:
            return []
        
        print("\n" + "="*60)
        print("OUTLIER DETECTION")
        print("="*60)
        
        outliers = []
        
        if method == 'iqr':
            # IQR method
            if HAS_NUMPY:
                q1 = np.percentile(self.voltages, 25)
                q3 = np.percentile(self.voltages, 75)
            else:
                sorted_v = sorted(self.voltages)
                n = len(sorted_v)
                q1 = sorted_v[n // 4]
                q3 = sorted_v[3 * n // 4]
            
            iqr = q3 - q1
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr
            
            for i, v in enumerate(self.voltages):
                if v < lower_bound or v > upper_bound:
                    outliers.append({
                        'index': i,
                        'value': v,
                        'timestamp': self.timestamps[i] if i < len(self.timestamps) else None,
                        'method': 'IQR',
                        'bound': 'lower' if v < lower_bound else 'upper'
                    })
            
            print(f"\nIQR Method:")
            print(f"  Q1: {q1:.4f} V, Q3: {q3:.4f} V, IQR: {iqr:.4f} V")
            print(f"  Lower bound: {lower_bound:.4f} V")
            print(f"  Upper bound: {upper_bound:.4f} V")
            print(f"  Outliers detected: {len(outliers)}")
            
        elif method == 'zscore' and HAS_NUMPY:
            mean_v = np.mean(self.voltages)
            std_v = np.std(self.voltages)
            
            z_scores = [(v - mean_v) / std_v for v in self.voltages]
            
            for i, (v, z) in enumerate(zip(self.voltages, z_scores)):
                if abs(z) > threshold:
                    outliers.append({
                        'index': i,
                        'value': v,
                        'timestamp': self.timestamps[i] if i < len(self.timestamps) else None,
                        'method': 'Z-Score',
                        'z_score': z
                    })
            
            print(f"\nZ-Score Method (threshold: ±{threshold}):")
            print(f"  Mean: {mean_v:.4f} V, Std: {std_v:.4f} V")
            print(f"  Outliers detected: {len(outliers)}")
        
        # Print outliers
        if outliers:
            print("\n  Outlier details:")
            for o in outliers[:10]:  # Show first 10
                ts = o['timestamp'][:19] if o['timestamp'] else 'N/A'
                print(f"    {ts}: {o['value']:.4f} V ({o['method']})")
            if len(outliers) > 10:
                print(f"    ... and {len(outliers) - 10} more")
        
        return outliers
    
    def distribution_analysis(self):
        """Analyze the distribution characteristics."""
        if not self.voltages or not HAS_NUMPY:
            print("Distribution analysis requires numpy")
            return {}
        
        print("\n" + "="*60)
        print("DISTRIBUTION ANALYSIS")
        print("="*60)
        
        results = {}
        
        # Histogram bins
        hist, bins = np.histogram(self.voltages, bins=10)
        results['histogram'] = {'counts': hist.tolist(), 'bins': bins.tolist()}
        
        print(f"\nHistogram (10 bins):")
        print(f"{'Range':<20} {'Count':>8} {'%':>8}")
        print("-" * 40)
        for i in range(len(hist)):
            pct = hist[i] / len(self.voltages) * 100
            print(f"{bins[i]:.3f} - {bins[i+1]:.3f} V  {hist[i]:>8} {pct:>7.1f}%")
        
        # Normality test (if scipy available)
        if HAS_SCIPY and len(self.voltages) >= 8:
            # Shapiro-Wilk test
            if len(self.voltages) <= 5000:
                stat, p_value = stats.shapiro(self.voltages)
                print(f"\nNormality Test (Shapiro-Wilk):")
                print(f"  Statistic: {stat:.4f}")
                print(f"  P-value: {p_value:.6f}")
                print(f"  Normal distribution: {'Yes' if p_value > 0.05 else 'No'}")
                results['normality'] = {'test': 'Shapiro-Wilk', 'statistic': stat, 'p_value': p_value}
            
            # Kolmogorov-Smirnov test against normal
            stat, p_value = stats.kstest(self.voltages, 'norm', args=(np.mean(self.voltages), np.std(self.voltages)))
            print(f"\nKolmogorov-Smirnov Test:")
            print(f"  Statistic: {stat:.4f}")
            print(f"  P-value: {p_value:.6f}")
        
        return results
    
    def time_series_patterns(self):
        """Analyze time-based patterns in the data."""
        if not self.timestamps or len(self.voltages) < 24:
            print("Insufficient data for time series analysis")
            return {}
        
        print("\n" + "="*60)
        print("TIME SERIES PATTERNS")
        print("="*60)
        
        # Hourly aggregation
        hourly_data = defaultdict(list)
        for ts, v in zip(self.timestamps, self.voltages):
            try:
                if isinstance(ts, str):
                    hour = int(ts[11:13]) if len(ts) > 13 else 0
                else:
                    hour = 0
                hourly_data[hour].append(v)
            except:
                continue
        
        print(f"\nHourly Voltage Patterns:")
        print(f"{'Hour':>6} {'Count':>6} {'Mean':>8} {'Std':>8} {'Range':>10}")
        print("-" * 50)
        
        for hour in sorted(hourly_data.keys()):
            values = hourly_data[hour]
            n = len(values)
            mean_v = sum(values) / n
            min_v = min(values)
            max_v = max(values)
            
            if n > 1:
                std_v = (sum((x - mean_v) ** 2 for x in values) / (n - 1)) ** 0.5
            else:
                std_v = 0
            
            print(f"{hour:>6}:00 {n:>6} {mean_v:>8.3f} {std_v:>8.3f} {max_v-min_v:>9.3f}")
        
        return hourly_data
    
    def generate_report(self, output_file='voltage_analysis_report.txt'):
        """Generate a comprehensive text report."""
        report_lines = []
        
        report_lines.append("="*70)
        report_lines.append("BATTERY VOLTAGE STATISTICAL ANALYSIS REPORT")
        report_lines.append("="*70)
        report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"Data Points: {len(self.voltages)}")
        report_lines.append(f"Time Range: {len(self.daily_stats)} days")
        report_lines.append("")
        
        # Save report
        output_path = os.path.join(os.path.dirname(__file__), '..', output_file)
        with open(output_path, 'w') as f:
            f.write('\n'.join(report_lines))
        
        print(f"\nReport saved to: {output_file}")
        return output_path
    
    def create_visualizations(self, output_dir='analysis_plots'):
        """Create visualization plots (if matplotlib available)."""
        if not HAS_MATPLOTLIB or not self.voltages:
            print("Visualizations require matplotlib")
            return []
        
        print("\n" + "="*60)
        print("GENERATING VISUALIZATIONS")
        print("="*60)
        
        output_dir = os.path.join(os.path.dirname(__file__), '..', output_dir)
        os.makedirs(output_dir, exist_ok=True)
        
        files = []
        
        # 1. Time series plot
        fig, ax = plt.subplots(figsize=(12, 6))
        ax.plot(range(len(self.voltages)), self.voltages, 'b-', linewidth=0.8)
        ax.axhline(y=np.mean(self.voltages), color='r', linestyle='--', label=f'Mean: {np.mean(self.voltages):.3f}V')
        ax.axhline(y=np.median(self.voltages), color='g', linestyle='--', label=f'Median: {np.median(self.voltages):.3f}V')
        ax.fill_between(range(len(self.voltages)), 
                        np.mean(self.voltages) - np.std(self.voltages),
                        np.mean(self.voltages) + np.std(self.voltages),
                        alpha=0.2, color='gray', label='±1 Std Dev')
        ax.set_xlabel('Sample Number')
        ax.set_ylabel('Voltage (V)')
        ax.set_title('Voltage Time Series')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        ts_file = os.path.join(output_dir, '01_timeseries.png')
        plt.savefig(ts_file, dpi=150, bbox_inches='tight')
        plt.close()
        files.append(ts_file)
        print(f"  ✓ Time series: {ts_file}")
        
        # 2. Histogram
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.hist(self.voltages, bins=20, color='skyblue', edgecolor='black', alpha=0.7)
        ax.axvline(x=np.mean(self.voltages), color='r', linestyle='--', linewidth=2, label=f'Mean: {np.mean(self.voltages):.3f}V')
        ax.axvline(x=np.median(self.voltages), color='g', linestyle='--', linewidth=2, label=f'Median: {np.median(self.voltages):.3f}V')
        ax.set_xlabel('Voltage (V)')
        ax.set_ylabel('Frequency')
        ax.set_title('Voltage Distribution Histogram')
        ax.legend()
        ax.grid(True, alpha=0.3, axis='y')
        
        hist_file = os.path.join(output_dir, '02_histogram.png')
        plt.savefig(hist_file, dpi=150, bbox_inches='tight')
        plt.close()
        files.append(hist_file)
        print(f"  ✓ Histogram: {hist_file}")
        
        # 3. Box plot
        fig, ax = plt.subplots(figsize=(8, 6))
        bp = ax.boxplot(self.voltages, vert=True, patch_artist=True,
                        labels=['Voltage'])
        bp['boxes'][0].set_facecolor('lightblue')
        ax.set_ylabel('Voltage (V)')
        ax.set_title('Voltage Distribution (Box Plot)')
        ax.grid(True, alpha=0.3, axis='y')
        
        box_file = os.path.join(output_dir, '03_boxplot.png')
        plt.savefig(box_file, dpi=150, bbox_inches='tight')
        plt.close()
        files.append(box_file)
        print(f"  ✓ Box plot: {box_file}")
        
        # 4. Daily statistics (if available)
        if self.daily_stats:
            dates = sorted(self.daily_stats.keys())
            means = [self.daily_stats[d]['mean'] for d in dates]
            mins = [self.daily_stats[d]['min'] for d in dates]
            maxs = [self.daily_stats[d]['max'] for d in dates]
            
            fig, ax = plt.subplots(figsize=(12, 6))
            x = range(len(dates))
            ax.plot(x, means, 'b-o', label='Mean', linewidth=2)
            ax.fill_between(x, mins, maxs, alpha=0.3, color='gray', label='Min-Max Range')
            ax.set_xticks(x)
            ax.set_xticklabels(dates, rotation=45, ha='right')
            ax.set_xlabel('Date')
            ax.set_ylabel('Voltage (V)')
            ax.set_title('Daily Voltage Statistics')
            ax.legend()
            ax.grid(True, alpha=0.3)
            plt.tight_layout()
            
            daily_file = os.path.join(output_dir, '04_daily_stats.png')
            plt.savefig(daily_file, dpi=150, bbox_inches='tight')
            plt.close()
            files.append(daily_file)
            print(f"  ✓ Daily stats: {daily_file}")
        
        print(f"\nAll plots saved to: {output_dir}/")
        return files


def main():
    """Main analysis function."""
    print("="*70)
    print("PHASE 1: EXPLORATORY STATISTICAL ANALYSIS")
    print("Battery Voltage Data from Arduino IoT Cloud")
    print("="*70)
    
    analyzer = VoltageAnalyzer()
    
    # Try to load data from multiple sources
    csv_path = '/root/.openclaw/workspace/battery_data/voltage_log.csv'
    if os.path.exists(csv_path):
        n = analyzer.load_from_csv(csv_path)
        print(f"Loaded {n} records from CSV")
    
    # Also fetch current data from API
    api_count = analyzer.fetch_from_api()
    
    # If insufficient data, generate samples for demonstration
    if len(analyzer.voltages) < 24:
        print(f"\nOnly {len(analyzer.voltages)} real data points available.")
        print("Generating sample data for demonstration of analysis methods...")
        analyzer.generate_sample_data(n_samples=168)  # 1 week hourly
    
    # Run all analyses
    stats_dict = analyzer.descriptive_statistics()
    daily_stats = analyzer.daily_aggregation()
    outliers = analyzer.detect_outliers(method='iqr')
    
    if HAS_NUMPY:
        dist_analysis = analyzer.distribution_analysis()
    
    time_patterns = analyzer.time_series_patterns()
    
    # Generate report
    analyzer.generate_report()
    
    # Create visualizations
    if HAS_MATPLOTLIB:
        plots = analyzer.create_visualizations()
    
    print("\n" + "="*70)
    print("PHASE 1 ANALYSIS COMPLETE")
    print("="*70)
    print("\nNext steps for automation:")
    print("  1. Collect more historical data (ongoing)")
    print("  2. Implement changepoint detection (Phase 2)")
    print("  3. Set up anomaly alerting thresholds")
    print("  4. Build predictive models (Phase 3)")
    
    return analyzer


if __name__ == '__main__':
    analyzer = main()
