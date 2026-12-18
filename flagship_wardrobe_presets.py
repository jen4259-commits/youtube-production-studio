"""Wardrobe preset planning; does not modify actor identity or render."""
SLOTS=frozenset(("top","bottom","shoes","outerwear","hair","jewelry","accessory"))
def plan_preset(actor_id,preset,catalog):
 if not actor_id or not preset: raise ValueError("empty actor or preset")
 actions=[]
 for slot,asset in sorted(preset.items()):
  if slot not in SLOTS: raise ValueError("unsupported slot")
  entry=catalog.get(asset,{})
  if entry.get("engine_import_verified") is not True or entry.get("wardrobe_slot")!=slot or actor_id not in entry.get("compatible_actors",[]): raise ValueError("asset not certified for actor and slot")
  actions.append(dict(action="wardrobe",id=actor_id,slot=slot,asset=asset,asset_verified=True))
 return actions
