#!/usr/bin/env python3
"""
Arduino IoT → GitHub Pipeline Orchestrator

This is the main entry point that coordinates:
1. Data collection from Arduino IoT Cloud
2. Report generation
3. Git commit and push

Usage:
    python run_pipeline.py                    # Run once
    python run_pipeline.py --schedule hourly  # Set up cron job
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Add scripts directory to path
scripts_dir = Path(__file__).parent
sys.path.insert(0, str(scripts_dir))

from arduino_collector import ArduinoIoTCollector
from report_generator import ReportGenerator
from git_publisher import GitPublisher


def run_pipeline(hours_back: int = 24, dry_run: bool = False) -> dict:
    """
    Run the full pipeline.
    
    Args:
        hours_back: Hours of historical data to fetch
        dry_run: If True, don't actually push to git
        
    Returns:
        dict with status and details
    """
    results = {
        'success': False,
        'timestamp': datetime.now().isoformat(),
        'steps': {}
    }
    
    try:
        # Step 1: Collect data
        print("=" * 50)
        print("STEP 1: Collecting data from Arduino IoT Cloud")
        print("=" * 50)
        
        collector = ArduinoIoTCollector()
        data = collector.collect_all_data(hours_back=hours_back)
        results['steps']['collect'] = {'status': 'success', 'things': len(data['things'])}
        print(f"✓ Collected data from {len(data['things'])} thing(s)")
        
        # Step 2: Generate report
        print("\n" + "=" * 50)
        print("STEP 2: Generating markdown report")
        print("=" * 50)
        
        generator = ReportGenerator()
        report_path = generator.generate_report(data)
        summary = generator.generate_summary(data)
        results['steps']['generate'] = {'status': 'success', 'path': report_path}
        print(f"✓ Generated report: {report_path}")
        print(f"  Summary: {summary}")
        
        # Step 3: Publish to GitHub
        if not dry_run:
            print("\n" + "=" * 50)
            print("STEP 3: Publishing to GitHub")
            print("=" * 50)
            
            publisher = GitPublisher()
            commit_hash = publisher.publish_report(report_path, summary)
            results['steps']['publish'] = {'status': 'success', 'commit': commit_hash}
            print(f"✓ Published to GitHub (commit: {commit_hash})")
        else:
            print("\n" + "=" * 50)
            print("STEP 3: SKIPPED (dry run)")
            print("=" * 50)
            results['steps']['publish'] = {'status': 'skipped', 'reason': 'dry_run'}
        
        results['success'] = True
        print("\n" + "=" * 50)
        print("✓ PIPELINE COMPLETED SUCCESSFULLY")
        print("=" * 50)
        
    except Exception as e:
        results['success'] = False
        results['error'] = str(e)
        print("\n" + "=" * 50)
        print(f"✗ PIPELINE FAILED: {e}")
        print("=" * 50)
        raise
    
    return results


def setup_cron(schedule: str = 'hourly'):
    """
    Set up a cron job to run the pipeline automatically.
    
    Args:
        schedule: 'hourly', 'daily', or cron expression
    """
    import subprocess
    
    pipeline_path = Path(__file__).resolve()
    
    if schedule == 'hourly':
        cron_expr = '0 * * * *'  # Every hour
    elif schedule == 'daily':
        cron_expr = '0 9 * * *'  # 9 AM daily
    elif schedule == 'every-6-hours':
        cron_expr = '0 */6 * * *'  # Every 6 hours
    else:
        cron_expr = schedule  # Assume custom cron expression
    
    # Build cron command
    cmd = f"{cron_expr} cd {pipeline_path.parent.parent} && python3 {pipeline_path} >> {pipeline_path.parent.parent}/logs/pipeline.log 2>&1"
    
    # Add to crontab
    # First, get existing crontab
    result = subprocess.run(['crontab', '-l'], capture_output=True, text=True)
    existing = result.stdout if result.returncode == 0 else ''
    
    # Check if already exists
    if str(pipeline_path) in existing:
        print(f"Cron job already exists for {pipeline_path}")
        return
    
    # Add new entry
    new_crontab = existing + f"\n# Arduino IoT Pipeline\n{cmd}\n"
    
    # Install new crontab
    subprocess.run(['crontab', '-'], input=new_crontab, text=True, check=True)
    print(f"✓ Cron job installed: {cron_expr}")
    print(f"  Command: {cmd}")


def check_setup() -> bool:
    """Check if all prerequisites are met."""
    checks = {
        'config_file': False,
        'git_repo': False,
        'python_deps': False,
        'git_remote': False
    }
    
    pipeline_dir = Path(__file__).parent.parent
    
    # Check config file
    config_path = pipeline_dir / 'config' / 'arduino_iot_config.json'
    checks['config_file'] = config_path.exists()
    
    # Check git repo
    git_dir = pipeline_dir / '.git'
    checks['git_repo'] = git_dir.exists()
    
    # Check Python deps (try importing)
    try:
        import iot_api_client
        import oauthlib
        checks['python_deps'] = True
    except ImportError:
        pass
    
    # Check git remote
    if checks['git_repo']:
        import subprocess
        result = subprocess.run(
            ['git', 'remote', 'get-url', 'origin'],
            cwd=pipeline_dir,
            capture_output=True
        )
        checks['git_remote'] = result.returncode == 0
    
    # Print results
    print("Setup Checklist:")
    print("-" * 40)
    for item, status in checks.items():
        symbol = "✓" if status else "✗"
        print(f"  {symbol} {item}")
    print("-" * 40)
    
    all_good = all(checks.values())
    if all_good:
        print("✓ All checks passed! Ready to run.")
    else:
        print("✗ Some checks failed. See above.")
    
    return all_good


def main():
    parser = argparse.ArgumentParser(
        description='Arduino IoT → GitHub Pipeline'
    )
    parser.add_argument(
        '--check', 
        action='store_true',
        help='Check setup prerequisites'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Run without pushing to GitHub'
    )
    parser.add_argument(
        '--hours',
        type=int,
        default=24,
        help='Hours of historical data to fetch (default: 24)'
    )
    parser.add_argument(
        '--schedule',
        choices=['hourly', 'daily', 'every-6-hours'],
        help='Set up automated cron job'
    )
    
    args = parser.parse_args()
    
    if args.check:
        success = check_setup()
        sys.exit(0 if success else 1)
    
    if args.schedule:
        setup_cron(args.schedule)
        return
    
    # Run the pipeline
    try:
        results = run_pipeline(
            hours_back=args.hours,
            dry_run=args.dry_run
        )
        print(f"\nResults:\n{json.dumps(results, indent=2)}")
    except Exception as e:
        print(f"\nPipeline failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
