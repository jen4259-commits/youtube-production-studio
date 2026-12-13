import datetime
import json


def run_cloud_04(
    project: str,
    vault_path: str = "/content/5tb_workspace/legal/chain_of_title.json",
) -> str:
    record = {
        "project": project,
        "rights_holder": "Jennifer Burdiek",
        "storage_tier": "5TB_CLOUD_VAULT",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "cost_usd": 0.00,
        "license": "100% Owned Original IP - Open Source / Zero Paid API",
    }
    with open(vault_path, "w") as f:
        json.dump(record, f, indent=2)
    return vault_path


if __name__ == "__main__":
    print("Cloud Legal & IP Vault ready.")
