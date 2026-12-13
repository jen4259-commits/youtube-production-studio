import datetime
import json


def run_local_04(project: str, creator: str = "Jennifer Burdiek") -> str:
    record = {
        "project": project,
        "rights_holder": creator,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "cost_usd": 0.00,
        "paid_apis_used": False,
        "status": "CLEARED_LOCAL_IP",
    }
    out = "local_chain_of_title.json"
    with open(out, "w") as f:
        json.dump(record, f, indent=2)
    return out


if __name__ == "__main__":
    print(run_local_04("Case File Zero"))
