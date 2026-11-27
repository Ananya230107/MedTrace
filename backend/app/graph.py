from itertools import islice

import networkx as nx
from rapidfuzz import fuzz


class CorporateGraph:
    def __init__(self, companies):
        self.graph = nx.DiGraph()
        for company in companies:
            self.graph.add_node(
                company["id"],
                name=company["name"],
                type=company["type"],
                cin=company.get("cin"),
                status=company["status"],
            )

        self._add_company_edges()

    def _add_company_edges(self):
        self.graph.add_node("facility-nashik", name="Nashik Manufacturing Facility", type="Facility")
        self.graph.add_node("facility-verna", name="Verna Manufacturing Facility", type="Facility")
        self.graph.add_node("director-gsk", name="Bhushan Akshikar", type="Director")
        self.graph.add_node("director-microlabs", name="Prasanth Sangli", type="Director")
        self.graph.add_node("brand-crocin", name="Crocin", type="Brand")
        self.graph.add_node("brand-dolo", name="Dolo", type="Brand")
        self.graph.add_node(
            "action-demo",
            name="Demo regulatory action",
            type="RegulatoryAction",
            status="synthetic",
        )

        self.graph.add_edge("director-gsk", "company-gsk", relation="DIRECTOR_OF", evidence="Demo synthetic relationship")
        self.graph.add_edge("director-microlabs", "company-microlabs", relation="DIRECTOR_OF", evidence="Demo synthetic relationship")
        self.graph.add_edge("company-gsk", "facility-nashik", relation="OPERATES_FACILITY", evidence="Public manufacturer address summary")
        self.graph.add_edge("company-microlabs", "facility-verna", relation="OPERATES_FACILITY", evidence="Public manufacturer address summary")
        self.graph.add_edge("company-gsk", "brand-crocin", relation="MARKETS", evidence="Brand name used in public product record")
        self.graph.add_edge("company-microlabs", "brand-dolo", relation="MARKETS", evidence="Brand name used in public product record")
        self.graph.add_edge("action-demo", "company-microlabs", relation="SUBJECT_TO_REGULATORY_ACTION", evidence="Synthetic demo evidence only")

    def resolve(self, query):
        exact = []
        fuzzy = []
        for node_id, data in self.graph.nodes(data=True):
            if data.get("type") != "Company":
                continue
            name = data["name"]
            cin = (data.get("cin") or "").lower()
            if query.lower() in {name.lower(), cin}:
                exact.append(node_id)
            score = fuzz.WRatio(query, name)
            if score >= 78:
                fuzzy.append({"id": node_id, "name": name, "score": round(score, 1)})
        return {"exact": exact, "fuzzy": fuzzy}

    def to_react_flow(self, company_id):
        subgraph = nx.Graph()
        if company_id not in self.graph:
            return {"nodes": [], "edges": []}
        subgraph.add_node(company_id, **self.graph.nodes[company_id])
        for neighbor in self.graph.neighbors(company_id):
            subgraph.add_node(neighbor, **self.graph.nodes[neighbor])
            subgraph.add_edge(company_id, neighbor)
        for neighbor in self.graph.predecessors(company_id):
            subgraph.add_node(neighbor, **self.graph.nodes[neighbor])
            subgraph.add_edge(neighbor, company_id)

        nodes = []
        edges = []
        for index, (node_id, data) in enumerate(subgraph.nodes(data=True)):
            degree = subgraph.degree(node_id)
            nodes.append(
                {
                    "id": node_id,
                    "type": "default",
                    "position": {"x": 260 + (index % 3) * 260, "y": 100 + (index // 3) * 180},
                    "data": {
                        "label": data.get("name", node_id),
                        "nodeType": data.get("type", "Association"),
                        "status": data.get("status", "association"),
                    },
                }
            )
        for source, target in subgraph.edges():
            source_key = source if source in self.graph else target
            target_key = target if target in self.graph else source
            edge_data = self.graph.get_edge_data(source_key, target_key)
            if not edge_data:
                edge_data = self.graph.get_edge_data(target_key, source_key)
            edges.append(
                {
                    "id": f"{source}-{target}",
                    "source": source,
                    "target": target,
                    "label": edge_data.get("relation", "ASSOCIATED_WITH") if edge_data else "ASSOCIATED_WITH",
                }
            )
        return {"nodes": nodes, "edges": edges}

    def explain_paths(self, source_id, target_id):
        if source_id not in self.graph or target_id not in self.graph:
            return []
        undirected = self.graph.to_undirected()
        if not nx.has_path(undirected, source_id, target_id):
            return []
        paths = list(islice(nx.all_simple_paths(undirected, source_id, target_id, cutoff=4), 3))
        explanations = []
        for path in paths:
            parts = []
            for left, right in zip(path, path[1:]):
                edge = self.graph.get_edge_data(left, right) or self.graph.get_edge_data(right, left)
                relation = edge.get("relation", "ASSOCIATED_WITH") if edge else "ASSOCIATED_WITH"
                parts.append(f"{relation} → {self.graph.nodes[right].get('name', right)}")
            explanations.append(" ".join(parts))
        return explanations
