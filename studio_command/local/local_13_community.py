import csv
import datetime


def run_local_13(platform: str, post_text: str, media_path: str) -> str:
    with open("local_social_queue.csv", "a", newline="") as f:
        csv.writer(f).writerow([
            datetime.datetime.now(datetime.timezone.utc).isoformat(),
            platform,
            post_text,
            media_path,
        ])
    return "local_social_queue.csv"


if __name__ == "__main__":
    print(run_local_13("YouTube", "Episode 1 Trailer", "trailer.mp4"))
