import boto3, os, time
from boto3.dynamodb.conditions import Key
from .config import settings

ddb = boto3.resource("dynamodb", region_name=settings.AWS_REGION)
table = ddb.Table(settings.DDB_TABLE)

def tenant_id_from_claims(claims) -> str:
    # prefer custom:tenant_id if present; else stable hash of sub
    return claims.get("custom:tenant_id") or f"t_{claims['sub']}"

def ensure_trial_subscription(tenant_id: str, user_id: str):
    # items: PK="TENANT#<id>", SK="SUBSCRIPTION#v1"
    pk = f"TENANT#{tenant_id}"; sk = "SUBSCRIPTION#v1"
    now = int(time.time())
    r = table.get_item(Key={"PK": pk, "SK": sk})
    if "Item" in r: return r["Item"]

    # create a free/ basic plan, trial window now..now+TRIAL_DAYS
    trial_end = now + settings.TRIAL_DAYS*24*3600
    item = {
        "PK": pk, "SK": sk,
        "plan": settings.PLAN_DEFAULT,  # "basic" until upgrade; trial unlock managed via trial_active flag
        "trial_start": now,
        "trial_end": trial_end,
        "seats_max": 5,
        "seats_used": 1,
        "created_by": user_id,
        "updated_at": now
    }
    table.put_item(Item=item)
    return item

def get_entitlements(tenant_id: str):
    sub = table.get_item(Key={"PK": f"TENANT#{tenant_id}", "SK": "SUBSCRIPTION#v1"}).get("Item")
    now = int(time.time())
    trial_active = bool(sub and now <= sub.get("trial_end",0))
    plan = (sub or {}).get("plan", settings.PLAN_DEFAULT)
    entitlements = {
        "plan": plan,
        "trial_active": trial_active,
        "features": {
            "basic_snapshot": True,
            "monthly": trial_active or plan in ("premium","enterprise"),
            "daily":   trial_active or plan in ("premium","enterprise"),
            "notifications": True
        },
        "seats": {"max": (sub or {}).get("seats_max",1), "used": (sub or {}).get("seats_used",1)}
    }
    return entitlements










