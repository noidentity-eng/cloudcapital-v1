import boto3
from botocore.exceptions import ClientError
from app.config import get_settings

def _keys(tenant_id: str):
    return {"PK": {"S": f"TENANT#{tenant_id}"}, "SK": {"S": "META"}}

def get_tenant_record(tenant_id: str) -> dict:
    """Fetch tenant metadata from DDB. Raises KeyError if not found."""
    settings = get_settings()
    ddb = boto3.client("dynamodb", region_name=settings.aws_region)
    try:
        resp = ddb.get_item(
            TableName=settings.ddb_table_name,
            Key=_keys(tenant_id),
            ConsistentRead=True,
        )
    except ClientError as e:
        raise RuntimeError(f"DDB get_item failed: {e}") from e

    item = resp.get("Item")
    if not item:
        raise KeyError(f"Tenant not found: {tenant_id}")

    def _s(attr):  # helper for String attrs
        return item.get(attr, {}).get("S")

    rec = {
        "tenant_id": _s("tenant_id"),
        "aws_account_id": _s("aws_account_id"),
        "external_id": _s("external_id"),
        "role_name": _s("role_name"),
        "role_arn": _s("role_arn"),
        "status": _s("status"),
    }
    # Basic validation
    if not rec["aws_account_id"] or not rec["external_id"]:
        raise ValueError(f"Incomplete tenant record for {tenant_id}")
    return rec
