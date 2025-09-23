import boto3
from typing import Dict, Any, List, Optional
from botocore.exceptions import ClientError
import structlog
from .config import settings

logger = structlog.get_logger()


class DynamoDBClient:
    def __init__(self):
        self.dynamodb = boto3.resource('dynamodb', region_name=settings.aws_region)
        self.table = self.dynamodb.Table(settings.ddb_table)
    
    def put_item(self, item: Dict[str, Any]) -> bool:
        """
        Put an item into the table
        """
        try:
            self.table.put_item(Item=item)
            logger.debug("Item put successfully", pk=item.get("PK"), sk=item.get("SK"))
            return True
        except ClientError as e:
            logger.error("Failed to put item", error=str(e), item=item)
            return False
    
    def get_item(self, pk: str, sk: str) -> Optional[Dict[str, Any]]:
        """
        Get an item by primary key
        """
        try:
            response = self.table.get_item(
                Key={
                    "PK": pk,
                    "SK": sk
                }
            )
            return response.get("Item")
        except ClientError as e:
            logger.error("Failed to get item", error=str(e), pk=pk, sk=sk)
            return None
    
    def update_item(self, pk: str, sk: str, updates: Dict[str, Any]) -> bool:
        """
        Update an item
        """
        try:
            # Build update expression
            update_expression = "SET " + ", ".join([f"{k} = :{k}" for k in updates.keys()])
            expression_values = {f":{k}": v for k, v in updates.items()}
            
            self.table.update_item(
                Key={
                    "PK": pk,
                    "SK": sk
                },
                UpdateExpression=update_expression,
                ExpressionAttributeValues=expression_values
            )
            logger.debug("Item updated successfully", pk=pk, sk=sk)
            return True
        except ClientError as e:
            logger.error("Failed to update item", error=str(e), pk=pk, sk=sk)
            return False
    
    def query(self, pk: str, sk_condition: str = None) -> List[Dict[str, Any]]:
        """
        Query items by partition key
        """
        try:
            query_params = {
                "KeyConditionExpression": "PK = :pk"
            }
            expression_values = {":pk": pk}
            
            if sk_condition:
                query_params["KeyConditionExpression"] += f" AND {sk_condition}"
            
            query_params["ExpressionAttributeValues"] = expression_values
            
            response = self.table.query(**query_params)
            return response.get("Items", [])
        except ClientError as e:
            logger.error("Failed to query items", error=str(e), pk=pk)
            return []
    
    def query_by_gsi(self, gsi_name: str, gsi_value: str) -> List[Dict[str, Any]]:
        """
        Query items by GSI
        """
        try:
            response = self.table.query(
                IndexName=gsi_name,
                KeyConditionExpression="GSI1PK = :gsi_value"
            )
            return response.get("Items", [])
        except ClientError as e:
            logger.error("Failed to query GSI", error=str(e), gsi_name=gsi_name, gsi_value=gsi_value)
            return []
    
    def get_tenant(self, tenant_id: str) -> Optional[Dict[str, Any]]:
        """
        Get tenant information
        """
        return self.get_item(f"TENANT#{tenant_id}", f"TENANT#{tenant_id}")
    
    def get_user_mapping(self, tenant_id: str, user_sub: str) -> Optional[Dict[str, Any]]:
        """
        Get user mapping for tenant
        """
        return self.get_item(f"TENANT#{tenant_id}", f"USER#{user_sub}")
    
    def create_tenant(self, tenant_id: str, plan: str = "basic", max_seats: int = 1) -> bool:
        """
        Create a new tenant
        """
        tenant_data = {
            "PK": f"TENANT#{tenant_id}",
            "SK": f"TENANT#{tenant_id}",
            "plan": plan,
            "max_seats": max_seats,
            "seats_used": 0,
            "features": self._get_plan_features(plan)
        }
        return self.put_item(tenant_data)
    
    def create_user_mapping(self, tenant_id: str, user_sub: str, email: str) -> bool:
        """
        Create user mapping for tenant
        """
        user_data = {
            "PK": f"TENANT#{tenant_id}",
            "SK": f"USER#{user_sub}",
            "email": email
        }
        return self.put_item(user_data)
    
    def get_or_create_tenant_for_user(self, user_sub: str, email: str) -> str:
        """
        Get or create tenant for user. Returns tenant_id.
        """
        # For now, create a simple tenant ID based on user_sub
        # In production, you might want a more sophisticated tenant assignment
        tenant_id = f"tenant-{user_sub[:8]}"
        
        # Check if tenant exists
        tenant = self.get_tenant(tenant_id)
        if not tenant:
            # Create tenant
            self.create_tenant(tenant_id)
            logger.info("Created new tenant", tenant_id=tenant_id, user_sub=user_sub)
        
        # Create user mapping if it doesn't exist
        user_mapping = self.get_user_mapping(tenant_id, user_sub)
        if not user_mapping:
            self.create_user_mapping(tenant_id, user_sub, email)
            logger.info("Created user mapping", tenant_id=tenant_id, user_sub=user_sub, email=email)
        
        return tenant_id
    
    def _get_plan_features(self, plan: str) -> List[str]:
        """
        Get features for a plan
        """
        features = {
            "basic": ["basic_snapshot"],
            "premium": ["basic_snapshot", "monthly_analysis", "daily_breakdown"],
            "enterprise": ["basic_snapshot", "monthly_analysis", "daily_breakdown", "custom_reports", "api_access"]
        }
        return features.get(plan, features["basic"])














