def validate_creation(request):
    mode=request.get("mode")
    if mode not in ("create","reuse","customize"):
        raise ValueError("Explicit creative mode required")
    description=request.get("description")
    if not isinstance(description,str) or not description.strip():
        raise ValueError("Creative direction required")
    asset=request.get("asset_id")
    if mode=="create" and asset is not None:
        raise ValueError("Blank canvas cannot require an existing asset")
    if mode!="create" and (not isinstance(asset,str) or not asset.strip()):
        raise ValueError("Existing asset identity required")
    return {"mode":mode,"description":description.strip(),"asset_id":asset,
            "state":"PLANNED","execution_authorized":False}
