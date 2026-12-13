import json


def run_cloud_07(
    character_name: str,
    lora_weights: str,
    nora_voice_ref: str,
    db_path: str = "/content/5tb_workspace/talent_registry.json",
) -> str:
    entry = {
        "character": character_name,
        "comfyui_character_lora": lora_weights,
        "nora_voice_embedding": nora_voice_ref,
        "unlimited_cloud_cloning": True,
    }
    with open(db_path, "w") as f:
        json.dump(entry, f, indent=2)
    return db_path


if __name__ == "__main__":
    print("Cloud Character LoRA & Nora Voice Registry ready.")
