import datetime
import json


def run_cloud_12(
    show: str,
    synopsis: str,
    out_path: str = "/content/5tb_workspace/press/epk_4k_package.json",
) -> str:
    epk = {
        "show": show,
        "date": str(datetime.date.today()),
        "synopsis": synopsis,
        "deliverables": [
            "4K_Trailer_ProRes.mov",
            "KeyArt_8K.png",
            "Full_Press_Kit.pdf",
        ],
    }
    with open(out_path, "w") as f:
        json.dump(epk, f, indent=2)
    return out_path


if __name__ == "__main__":
    print("Cloud 4K EPK Generator ready.")
