# 🧠 Graph Algorithms Explanation

I have enhanced the Graph Engine with two powerful algorithms: **Critical Path Analysis** (for single journeys) and **Centrality Analysis** (for the whole network).

## 1. Critical Path Analysis (The "Bottleneck" Finder)
**Algorithmic Concept**: *Pareto Principle / Constraint Theory*.

For any given Shipment Path (e.g., `AMS -> PAR -> ROM`), not all legs are equal. Some legs define the total speed (longest duration), while others introduce inefficiency (delays).

### How I Implemented It (`Path.get_critical_legs`)
1.  **Iterate**: The algorithm scans every edge in the path.
2.  **Score**: Each edge is scored based on two factors:
    *   **Traffic Ban Delay**: High priority. If a leg has a ban delay, it is immediately a "Critical" bottleneck.
    *   **Duration**: Secondary priority. The longest legs are the natural constraints of the journey.
3.  **Sort & Select**:
    *   I sort all edges by `(Ban Delay DESC, Duration DESC)`.
    *   I return the top offenders.

### Why this is useful?
When you view a route in the CLI, you will now see a **Red Panel** highlighting exactly *why* a route is taking so long.
*   *Example*: "Leg 2 (PAR->ROM) is Critical: 4.5h Delay".

---

## 2. Centrality Analysis (The "Hub" Finder)
**Algorithmic Concept**: *Weighted Degree Centrality*.

In a complex network, we need to know which Hubs are the most important. If a Hub handling 50% of our volume goes down, it's a disaster.

### How I Implemented It (`Graph.calculate_degree_centrality`)
1.  **Iterate**: The algorithm scans **every single path** in the entire network.
2.  **Vote**: For every path that touches a Node (Origin, Destination, or Intermediate Hub), that Node gets a "Vote".
3.  **Weight**: The vote is weighted by the **Pallet Volume** of the path.
    *   *Logic*: A hub handling 1 huge truck is more "central" (in terms of load) than a hub handling 1 small van.
4.  **Rank**: I sum up the volumes and sort data descending.

### Why this is useful?
In the CLI "Network Statistics" mode, you can now see the **Top 10 Busiest Hubs**.
*   *Example*: "1. JED_SC (Volume: 5,400, Connections: 120)"
*   This tells you immediately where your infrastructure stress points are.

---

## 3. Dijkstra's Algorithm (Route Optimization)
**Algorithmic Concept**: *Shortest Path in Weighted Graph*.

This algorithm ignores the actual shipment history and calculates the **theoretical fastest possible route** between the Origin and Destination using the network's ideal travel times.

### How I Implemented It (`Graph.find_shortest_path_dijkstra`)
1.  **Adjacency Matrix**: The graph builds a map of which Hubs connect to which.
2.  **Breadth-First Search (Priority Queue)**: It explores paths from the Origin, always choosing the "fastest" next step first.
3.  **Result**: It outputs the sequence of hubs that *would* result in the minimum travel time.

### Why this is useful?
In the CLI Route Analysis, a **Blue Panel** now appears comparing your shipment's actual time vs the optimal time.
*   *Example*: "Inefficiency Gap: +5.2 hrs vs Optimal".
*   This reveals if your routing logic is inefficient compared to the physical network possibilities.
