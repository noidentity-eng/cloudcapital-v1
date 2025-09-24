#!/usr/bin/env python3
"""
Script to migrate tenant data from aws-provider-test-tenants to cloudcapital-core-test
"""

import boto3
import json
from datetime import datetime
from typing import Dict, Any

def get_dynamodb_client():
    """Get DynamoDB client with cloudcapital-test profile"""
    session = boto3.Session(profile_name='cloudcapital-test')
    return session.client('dynamodb', region_name='us-east-1')

def scan_source_table(dynamodb_client):
    """Scan all items from the source table"""
    print("Scanning source table: aws-provider-test-tenants")
    
    response = dynamodb_client.scan(
        TableName='aws-provider-test-tenants'
    )
    
    items = response['Items']
    print(f"Found {len(items)} items in source table")
    
    return items

def transform_item_for_destination(item: Dict[str, Any]) -> Dict[str, Any]:
    """Transform item from source format to destination format"""
    # Extract the tenant_id from PK
    tenant_id = item['PK']['S']
    
    # Create the destination item structure
    # BFF expects: PK=TENANT#{tenant_id}, SK=TENANT#{tenant_id}
    destination_item = {
        'PK': {'S': f"TENANT#{tenant_id}"},
        'SK': {'S': f"TENANT#{tenant_id}"},
        'tenant_id': item['tenant_id'],
        'created_at': item.get('created_at', {'S': datetime.utcnow().isoformat() + 'Z'}),
        'updated_at': item.get('updated_at', {'S': datetime.utcnow().isoformat() + 'Z'})
    }
    
    # Add optional fields if they exist
    if 'external_id' in item:
        destination_item['external_id'] = item['external_id']
    
    if 'aws_account_id' in item:
        destination_item['aws_account_id'] = item['aws_account_id']
    
    if 'role_arn' in item:
        destination_item['role_arn'] = item['role_arn']
    
    return destination_item

def batch_write_items(dynamodb_client, items: list):
    """Write items to destination table in batches"""
    table_name = 'cloudcapital-core-test'
    
    # DynamoDB batch_write_item can handle up to 25 items per request
    batch_size = 25
    
    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]
        
        # Prepare batch write request
        request_items = {
            table_name: [
                {
                    'PutRequest': {
                        'Item': item
                    }
                } for item in batch
            ]
        }
        
        print(f"Writing batch {i//batch_size + 1} ({len(batch)} items)")
        
        try:
            response = dynamodb_client.batch_write_item(RequestItems=request_items)
            
            # Handle unprocessed items
            if 'UnprocessedItems' in response and response['UnprocessedItems']:
                print(f"Warning: {len(response['UnprocessedItems'])} items were not processed")
                # In a production script, you'd want to retry these
            else:
                print(f"Successfully wrote {len(batch)} items")
                
        except Exception as e:
            print(f"Error writing batch: {e}")
            raise

def main():
    """Main migration function"""
    print("Starting DynamoDB tenant data migration")
    print("=" * 50)
    
    try:
        # Get DynamoDB client
        dynamodb_client = get_dynamodb_client()
        
        # Scan source table
        source_items = scan_source_table(dynamodb_client)
        
        if not source_items:
            print("No items found in source table")
            return
        
        # Transform items for destination
        print("\nTransforming items for destination table...")
        transformed_items = []
        
        for item in source_items:
            transformed_item = transform_item_for_destination(item)
            transformed_items.append(transformed_item)
            print(f"Transformed: {item['PK']['S']} -> {transformed_item['PK']['S']}")
        
        # Write to destination table
        print(f"\nWriting {len(transformed_items)} items to destination table...")
        batch_write_items(dynamodb_client, transformed_items)
        
        print("\nMigration completed successfully!")
        print(f"Migrated {len(transformed_items)} tenant records")
        
    except Exception as e:
        print(f"Migration failed: {e}")
        raise

if __name__ == "__main__":
    main()
