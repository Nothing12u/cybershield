from typing import Dict, List, Any
import networkx as nx
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession

# Import database models
from app.models_investigation import Suspect, NetworkEdge

async def get_suspect_network(suspect_id: str, db: AsyncSession, depth: int = 2) -> Dict[str, Any]:
    # 1. Retrieve all suspects
    suspects_stmt = select(Suspect)
    suspects_res = await db.execute(suspects_stmt)
    suspects = suspects_res.scalars().all()
    suspect_map = {s.id: s for s in suspects}
    
    # 2. Retrieve all network edges
    edges_stmt = select(NetworkEdge)
    edges_res = await db.execute(edges_stmt)
    edges = edges_res.scalars().all()
    
    # 3. Build NetworkX graph
    G = nx.Graph()
    for edge in edges:
        G.add_edge(
            edge.suspect_id_a, 
            edge.suspect_id_b, 
            relation_type=edge.relation_type, 
            weight=edge.weight
        )
        
    # Check if target suspect is present in graph
    if suspect_id not in G:
        # Return single node representing the suspect if they have no links yet
        target_s = suspect_map.get(suspect_id)
        if not target_s:
            return {"nodes": [], "links": []}
        return {
            "nodes": [{
                "id": target_s.id,
                "name": target_s.name,
                "risk_level": target_s.risk_level,
                "risk_score": target_s.risk_score
            }],
            "links": []
        }
        
    # 4. Fetch latest location logs for all suspects to geolocate network map nodes
    from app.models_investigation import LocationLog
    locs_stmt = select(LocationLog)
    locs_res = await db.execute(locs_stmt)
    all_locs = locs_res.scalars().all()
    
    latest_locs = {}
    for log in all_locs:
        existing = latest_locs.get(log.suspect_id)
        if not existing or log.timestamp > existing.timestamp:
            latest_locs[log.suspect_id] = log

    # 5. Extract ego subgraph or nodes within shortest path length of depth hops
    lengths = nx.single_source_shortest_path_length(G, suspect_id, cutoff=depth)
    subgraph_nodes = set(lengths.keys())
    sub_G = G.subgraph(subgraph_nodes)
    
    # 6. Build nodes and links output list
    nodes_out = []
    for node_id in sub_G.nodes():
        sus = suspect_map.get(node_id)
        loc = latest_locs.get(node_id)
        
        if loc:
            lat, lon = loc.latitude, loc.longitude
        else:
            # Deterministic coordinates shift based on suspect ID hash to keep them visible
            import hashlib
            h = int(hashlib.md5(node_id.encode()).hexdigest(), 16)
            lat = 37.7749 + (h % 100 - 50) / 5000.0
            lon = -122.4194 + ((h // 100) % 100 - 50) / 5000.0

        if sus:
            nodes_out.append({
                "id": sus.id,
                "name": sus.name,
                "risk_level": sus.risk_level,
                "risk_score": sus.risk_score,
                "latitude": lat,
                "longitude": lon
            })
        else:
            nodes_out.append({
                "id": node_id,
                "name": f"Unknown Suspect ({node_id[:6]})",
                "risk_level": "Medium",
                "risk_score": 0.5,
                "latitude": lat,
                "longitude": lon
            })
            
    links_out = []
    for u, v, data in sub_G.edges(data=True):
        links_out.append({
            "source": u,
            "target": v,
            "relation_type": data.get("relation_type", "Linked"),
            "weight": float(data.get("weight", 1.0))
        })
        
    return {
        "nodes": nodes_out,
        "links": links_out
    }
