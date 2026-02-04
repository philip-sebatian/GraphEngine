from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Optional
import pandas as pd

@dataclass
class Node:
    """Represents a Hub or Location."""
    name: str

    def __hash__(self):
        return hash(self.name)
    
    def __eq__(self, other):
        return isinstance(other, Node) and self.name == other.name

@dataclass
class Edge:
    """Represents a Leg (movement or process) between two nodes."""
    id: str
    source: Node
    target: Node
    
    # Timing
    origin_cpt: datetime
    destination_cit: datetime
    travel_time_ideal: float  # hours
    
    # Resources
    num_truck: int = 0
    num_trailer: int = 0
    num_hiroof: int = 0
    
    # Cost & Volume
    total_cost: float = 0.0
    total_leg_volume: float = 0.0  # Total pallets on this leg (vehicle)
    
    def __post_init__(self):
        # Calculate actual duration immediately
        self.actual_duration = (self.destination_cit - self.origin_cpt).total_seconds() / 3600.0
        
    @property
    def is_transport_leg(self) -> bool:
        return self.travel_time_ideal > 0

    @property
    def is_heavy_vehicle(self) -> bool:
        return (self.num_truck > 0) or (self.num_trailer > 0)

    @property
    def raw_delay(self) -> float:
        return max(0.0, self.actual_duration - self.travel_time_ideal)

    @property
    def ban_delay(self) -> float:
        """
        Rule: If heavy vehicle and it's a transport leg (>0 travel time), 
        attribute delay to 'Ban'.
        """
        if self.is_heavy_vehicle and self.is_transport_leg:
            return self.raw_delay
        return 0.0

    def calculate_cost_share(self, path_pallet_count: float) -> float:
        """Calculates the cost attributed to a specific shipment volume."""
        if self.total_leg_volume <= 0:
            return 0.0
        share_ratio = path_pallet_count / self.total_leg_volume
        return share_ratio * self.total_cost

@dataclass
class Path:
    """Represents a sequence of edges (a full journey)."""
    id: str
    edges: List[Edge] = field(default_factory=list)
    total_pallet_count: float = 0.0
    
    # Timing from Path Data
    origin_cpt: Optional[datetime] = None
    destination_cit: Optional[datetime] = None
    
    def add_edge(self, edge: Edge):
        self.edges.append(edge)

    @property
    def origin(self) -> str:
        if not self.edges: return "Unknown"
        return self.edges[0].source.name

    @property
    def destination(self) -> str:
        if not self.edges: return "Unknown"
        return self.edges[-1].target.name

    @property
    def total_transit_time(self) -> float:
        if self.origin_cpt and self.destination_cit:
            return (self.destination_cit - self.origin_cpt).total_seconds() / 3600.0
        return 0.0

    @property
    def total_ban_delay(self) -> float:
        return sum(edge.ban_delay for edge in self.edges)

    @property
    def total_cost_share(self) -> float:
        return sum(edge.calculate_cost_share(self.total_pallet_count) for edge in self.edges)

    @property
    def purity_type(self) -> str:
        """
        Derived logic: Path is 'direct' only if NONE of its transport legs are shared.
        Sharing is defined externally usually, but here we can check if 
        total_leg_volume > total_pallet_count roughly implies sharing if consistent.
        However, strictly adhering to the prompt's logic requires checking unique IDs per leg.
        For now, we will leave complex purity logic to the Graph or Loading phase if needed,
        but a simple heuristic: if leg volume > path volume + epsilon -> shared.
        """
        for edge in self.edges:
            if edge.is_transport_leg:
                # Floating point tolerance check
                if edge.total_leg_volume > (self.total_pallet_count + 0.001):
                    return "Shared"
        return "Direct"

    def get_critical_legs(self) -> List[Edge]:
        """
        CRITICAL PATH ANALYSIS (Path Level)
        Identifies legs that are 'Critical' to the timeline.
        In this context, Critical Legs are those contributing to Delays or 
        constituting the majority of the transit time (Pareto Principle).
        Returns: List of edges sorted by impact (Ban Delay + Duration).
        """
        # Sort edges by (Ban Delay Desc, Actual Duration Desc)
        sorted_edges = sorted(
            self.edges, 
            key=lambda e: (e.ban_delay, e.actual_duration), 
            reverse=True
        )
        # Return top contributors (e.g., those with ANY ban delay, or top 3 long legs)
        critical = [e for e in sorted_edges if e.ban_delay > 0]
        if not critical:
            # If no delays, return the longest leg (the bottleneck of speed)
            critical = [sorted_edges[0]] if sorted_edges else []
        return critical



class Graph:
    """Manages the network of Nodes and Paths."""
    def __init__(self):
        self.nodes: Dict[str, Node] = {}
        self.paths: Dict[str, Path] = {}
        # Index to find all paths sharing a specific transport leg
        # Key: (origin_name, dest_name, origin_cpt_time)
        self.leg_index: Dict[tuple, List[Path]] = {}
        # Adjacency list for Routing ALgorithms (Node -> List[Edge])
        self.adjacency: Dict[str, List[Edge]] = {}

    def get_or_create_node(self, name: str) -> Node:
        if name not in self.nodes:
            self.nodes[name] = Node(name)
        return self.nodes[name]

    def add_path(self, path: Path):
        self.paths[path.id] = path
        
        # Index the legs for shared volume lookup AND build adjacency
        for edge in path.edges:
            if edge.is_transport_leg:
                # Shared Volume Index
                key = (edge.source.name, edge.target.name, edge.origin_cpt)
                if key not in self.leg_index:
                    self.leg_index[key] = []
                self.leg_index[key].append(path)
                
                # Adjacency List (ignoring specific times for generic routing graph)
                if edge.source.name not in self.adjacency:
                    self.adjacency[edge.source.name] = []
                # Check if this link exists generally (to avoid duplicates in simple routing graph)
                # For Dijkstra we want the "best" edge availability. 
                # Simplification: Add it, Dijkstra handles multiple edges fine.
                self.adjacency[edge.source.name].append(edge)

    def get_paths_by_route(self, origin: str, destination: str) -> List[Path]:
        results = []
        for p in self.paths.values():
            if p.origin == origin and p.destination == destination:
                results.append(p)
        return results
        
    def get_shared_paths_on_edge(self, edge: Edge) -> List[Path]:
        """Returns all paths that share the same leg (Origin, Dest, Time) as the given edge."""
        if not edge.is_transport_leg:
            return []
        
        key = (edge.source.name, edge.target.name, edge.origin_cpt)
        return self.leg_index.get(key, [])
        
    def calculate_total_volume_on_edge(self, edge: Edge) -> float:
        """Calculates total volume by summing up pallet counts of all paths on this edge."""
        shared_paths = self.get_shared_paths_on_edge(edge)
        return sum(p.total_pallet_count for p in shared_paths)

    def calculate_degree_centrality(self) -> List[Dict]:
        """
        CENTRALITY ANALYSIS (Network Level)
        Calculates 'Degree Centrality' weighted by Volume.
        Identifies which Nodes are the most critical Hubs in the network.
        Returns: List of Dicts {'node': str, 'degree': int, 'volume': float} sorted by volume.
        """
        stats = {}
        for node_name in self.nodes:
            stats[node_name] = {'degree': 0, 'volume': 0.0}
            
        for path in self.paths.values():
            # Origin and Dest get volume credit
            stats[path.origin]['volume'] += path.total_pallet_count
            stats[path.origin]['degree'] += 1
            stats[path.destination]['volume'] += path.total_pallet_count
            stats[path.destination]['degree'] += 1
            
            # Intermediate nodes (from edges)
            for edge in path.edges:
                # We count 'target' of every edge as an interaction
                t_name = edge.target.name
                if t_name in stats: # Avoid double counting if needed, but simple flow count:
                    stats[t_name]['volume'] += path.total_pallet_count
                    stats[t_name]['degree'] += 1
                    
        # Format and Sort
        result = []
        for name, data in stats.items():
            result.append({
                'node': name,
                'degree': data['degree'],
                'volume': data['volume']
            })
            
        # Sort by Volume Descending (Weighted Centrality)
        return sorted(result, key=lambda x: x['volume'], reverse=True)

    def find_shortest_path_dijkstra(self, start_node: str, end_node: str) -> Dict:
        """
        DIJKSTRA'S ALGORITHM (Routing)
        Finds the theoretical fastest route between two nodes based on 'Travel Time Ideal'.
        Returns: Dict {'transit_time': float, 'path': List[str]}
        """
        import heapq
        
        # Priority Queue: (current_time, current_node_name, path_list)
        queue = [(0, start_node, [])]
        visited = set()
        min_times = {start_node: 0}
        
        while queue:
            (current_time, current_node, path) = heapq.heappop(queue)
            
            if current_node in visited:
                continue
            visited.add(current_node)
            
            path = path + [current_node]
            
            if current_node == end_node:
                return {'transit_time': current_time, 'path': path}
            
            # Explore neighbors
            if current_node in self.adjacency:
                for edge in self.adjacency[current_node]:
                    neighbor = edge.target.name
                    weight = edge.travel_time_ideal
                    
                    if neighbor not in visited:
                        old_cost = min_times.get(neighbor, float('inf'))
                        new_cost = current_time + weight
                        
                        if new_cost < old_cost:
                            min_times[neighbor] = new_cost
                            heapq.heappush(queue, (new_cost, neighbor, path))
                            
        return None

