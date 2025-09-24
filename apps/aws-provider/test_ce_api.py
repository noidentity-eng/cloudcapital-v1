#!/usr/bin/env python3
"""
Test script to verify Cost Explorer API response structure
"""
import boto3
import json
from datetime import datetime, timedelta

def test_cost_explorer_api():
    """Test Cost Explorer API with the same parameters as the service"""
    
    # Create Cost Explorer client
    ce_client = boto3.client('ce', region_name='us-east-1')
    
    # Calculate date range (same as in the service)
    today_utc = datetime.utcnow()
    first_of_month = today_utc.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    print(f"Testing Cost Explorer API from {first_of_month.strftime('%Y-%m-%d')} to {today_utc.strftime('%Y-%m-%d')}")
    
    # Test parameters (same as in the service)
    ce_params = {
        'TimePeriod': {
            'Start': first_of_month.strftime('%Y-%m-%d'),
            'End': today_utc.strftime('%Y-%m-%d')
        },
        'Granularity': 'DAILY',
        'Metrics': ['UnblendedCost'],
        'Filter': {
            'Not': {
                'Dimensions': {
                    'Key': 'RECORD_TYPE',
                    'Values': ['Credit', 'Refund', 'Upfront']
                }
            }
        }
    }
    
    try:
        print("Calling Cost Explorer API...")
        response = ce_client.get_cost_and_usage(**ce_params)
        
        print("\n=== RESPONSE STRUCTURE ===")
        print(f"Response keys: {list(response.keys())}")
        print(f"ResultsByTime count: {len(response.get('ResultsByTime', []))}")
        
        if response.get('ResultsByTime'):
            first_result = response['ResultsByTime'][0]
            print(f"\n=== FIRST RESULT STRUCTURE ===")
            print(f"First result keys: {list(first_result.keys())}")
            
            if 'Total' in first_result:
                total = first_result['Total']
                print(f"Total keys: {list(total.keys())}")
                
                if 'UnblendedCost' in total:
                    unblended_cost = total['UnblendedCost']
                    print(f"UnblendedCost type: {type(unblended_cost)}")
                    print(f"UnblendedCost value: {unblended_cost}")
                    
                    if isinstance(unblended_cost, dict) and 'Amount' in unblended_cost:
                        print(f"Amount: {unblended_cost['Amount']}")
                    else:
                        print("UnblendedCost is not a dict or doesn't have Amount")
                else:
                    print("No UnblendedCost in Total")
            else:
                print("No Total in first result")
        
        print("\n=== FULL RESPONSE ===")
        print(json.dumps(response, indent=2, default=str))
        
    except Exception as e:
        print(f"Error calling Cost Explorer API: {e}")
        print(f"Error type: {type(e).__name__}")

if __name__ == "__main__":
    test_cost_explorer_api()
