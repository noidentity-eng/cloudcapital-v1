# app/debug_api.py
from fastapi import APIRouter, HTTPException, Request
import os, boto3, botocore
from datetime import datetime

DEBUG = os.getenv("DEBUG_MODE", "false").lower() == "true"
router = APIRouter(prefix="/_debug", tags=["debug"])

def _guard():
    if not DEBUG:
        raise HTTPException(status_code=404, detail="Not found")

def _cfg():
    return {
        "region": os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1",
        "table": os.getenv("TENANTS_TABLE_NAME"),
        "pk": os.getenv("TENANTS_PK_ATTR", "PK"),
        "sk": os.getenv("TENANTS_SK_ATTR") or "",
        "gsi_name": os.getenv("TENANTS_GSI_NAME") or "",
        "gsi_pk": os.getenv("TENANTS_GSI_PK_ATTR") or "",
    }

def _ddb(region):
    # No special config; boto3 will use task role
    return boto3.client("dynamodb", region_name=region)

def _ok(payload): return {"ok": True, **payload}
def _err(message, **kw): return {"ok": False, "error": {"message": message, **kw}}

@router.get("/test")
def test():
    _guard()
    return _ok({"now": datetime.utcnow().isoformat() + "Z"})

@router.get("/config")
def config():
    _guard()
    c = _cfg()
    out = {"now": datetime.utcnow().isoformat() + "Z", "config": c}
    # STS whoami
    try:
        out["sts_caller"] = boto3.client("sts").get_caller_identity()
    except Exception as e:
        out["sts_caller"] = _err("sts_get_caller_identity_failed", type=type(e).__name__, detail=str(e))
    # Describe table (may fail if IAM missing)
    try:
        ddb = _ddb(c["region"])
        desc = ddb.describe_table(TableName=c["table"])
        out["table_summary"] = {
            "TableArn": desc["Table"]["TableArn"],
            "KeySchema": desc["Table"]["KeySchema"],
            "GlobalSecondaryIndexes": [
                {"IndexName": g["IndexName"], "KeySchema": g["KeySchema"]}
                for g in desc["Table"].get("GlobalSecondaryIndexes", [])
            ],
            "ItemCount": desc["Table"].get("ItemCount"),
        }
        return _ok(out)
    except botocore.exceptions.ClientError as e:
        return _err(
            "describe_table_failed",
            code=e.response["Error"]["Code"],
            detail=e.response["Error"].get("Message"),
            **out
        )
    except Exception as e:
        return _err("describe_table_failed", type=type(e).__name__, detail=str(e), **out)

def _get_item(ddb, table, key):
    return ddb.get_item(
        TableName=table,
        Key=key,
        ConsistentRead=True,
        ReturnConsumedCapacity="TOTAL",
    )

@router.get("/tenant/{tenant_id}")
def tenant(tenant_id: str):
    _guard()
    c = _cfg()
    ddb = _ddb(c["region"])
    tried = []
    try:
        # Try canonical key structure first
        k1 = {c["pk"]: {"S": tenant_id}, c["sk"]: {"S": "TENANT"}}
        r1 = _get_item(ddb, c["table"], k1)
        tried.append({"key": k1, "cc": r1.get("ConsumedCapacity")})
        item = r1.get("Item")
        if not item:
            # Fallback to old format for backward compatibility
            k2 = {c["pk"]: {"S": tenant_id}}
            r2 = _get_item(ddb, c["table"], k2)
            tried.append({"key": k2, "cc": r2.get("ConsumedCapacity")})
            item = r2.get("Item")
        return _ok({"tried": tried, "found": bool(item), "item": item})
    except botocore.exceptions.ClientError as e:
        return _err(
            "get_item_failed",
            code=e.response["Error"]["Code"],
            detail=e.response["Error"].get("Message"),
            tried=tried,
            config=c
        )
    except Exception as e:
        return _err("get_item_failed", type=type(e).__name__, detail=str(e), tried=tried, config=c)

def _validate_item(item: dict):
    reasons = []
    if not item:
        return {"ok": False, "reasons": ["missing:item"]}
    required = ("tenant_id", "role_arn", "external_id")
    for f in required:
        if f not in item:
            reasons.append(f"missing:{f}")
    status = item.get("status", {"S": "active"})["S"]
    if status != "active":
        reasons.append(f"status:{status}")
    return {"ok": len(reasons) == 0, "reasons": reasons}

@router.get("/validate/{tenant_id}")
def validate(tenant_id: str):
    _guard()
    c = _cfg()
    ddb = _ddb(c["region"])
    try:
        # Try canonical key structure first
        r = _get_item(ddb, c["table"], {c["pk"]: {"S": tenant_id}, c["sk"]: {"S": "TENANT"}})
        item = r.get("Item")
        if not item:
            # Fallback to old format for backward compatibility
            r = _get_item(ddb, c["table"], {c["pk"]: {"S": tenant_id}})
            item = r.get("Item")
        verdict = _validate_item(item)
        return _ok({"tenant_id": tenant_id, "found": bool(item), "verdict": verdict, "raw": item})
    except botocore.exceptions.ClientError as e:
        return _err("validate_failed", code=e.response["Error"]["Code"], detail=e.response["Error"].get("Message"), config=c)
    except Exception as e:
        return _err("validate_failed", type=type(e).__name__, detail=str(e), config=c)