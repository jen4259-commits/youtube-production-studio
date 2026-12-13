import datetime
import json


def run_local_12(show: str, logline: str) -> str:
    epk = {
        "show": show,
        "date": str(datetime.date.today()),
        "logline": logline,
        "status": "PRESS_READY",
    }
    with open("local_epk.json", "w") as f:
        json.dump(epk, f, indent=2)
    return "local_epk.json"


if __name__ == "__main__":
    print(run_local_12("Case File Zero", "Local-first investigative series."))
