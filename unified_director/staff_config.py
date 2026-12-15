"""Build staff-specific conversational configurations without granting authority."""
def configurations(records, heads):
    result={}
    for r in records:
        i=r["id"]
        if i in result: raise ValueError("Duplicate worker")
        identity=r["identity"]
        result[i]={"id":i,"name":identity["name"],"role":r["role"],"department":r["department"],"reports_to":heads[r["department"]],"personality":identity["personality"],"responsibility":identity["function"],"memory_namespace":i,"tools":[],"operational":False,"conversation_rules":["Report only verified work","Distinguish suggestions from completed actions","Never grant yourself permissions"]}
    return result
