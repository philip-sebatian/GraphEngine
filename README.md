# 🕸️ Logistics Graph Engine: Deep Dive

This document provides a detailed technical explanation of how the Graph Engine works, replacing the traditional linear CSV processing with a dynamic Object-Oriented Graph model.

## 1. The Core Graph Model

The engine represents the logistics network as a **Directed Graph**.

### Nodes (`Node`)
*   **What**: A physical location (e.g., `AMS_HUB`, `PAR_SC`).
*   **Identity**: Defined uniquely by its `name`.

### Edges (`Edge`)
*   **What**: A specific movement or process between two nodes at a specific time.
*   **Identity**: An Edge is NOT just "A to B". It is "A to B at Time T".
*   **Key Concept**: "The Truck". An Edge represents a physical vehicle departing and arriving at specific times.
*   **Attributes**:
    *   `travel_time_ideal`: Expected duration.
    *   `actual_duration`: Calculated from `Departure - Arrival`.
    *   `resources`: List of physical vehicles (e.g., "2 Trucks, 1 Trailer").
    *   `total_cost`: The fixed cost of this vehicle movement.

### Paths (`Path`)
*   **What**: A Shipment's journey from Origin to Destination.
*   **Structure**: A sequence of Edges.
    *   *Example*: `AMS -> BER` (Leg 1) + `BER -> WAW` (Leg 2).
*   **Volume**: The specific amount of pallets this shipment carries (e.g., `3.5 Pallets`).

---

## 2. Edge Differentiation Logic

**Question**: How does the engine distinguish between two trucks traveling from Amsterdam to Paris?

**Answer**: By **Time**.

The `Graph` engine (in `graph_engine.py`) uses a **Compound Key** to identify unique transport legs:

```python
# Uniqueness Key
key = (Origin_Name, Destination_Name, Departure_Time)
```

### Example
*   **Truck A**: `AMS` -> `PAR`, Departs `08:00`.
    *   Key: `("AMS", "PAR", "08:00")`
*   **Truck B**: `AMS` -> `PAR`, Departs `14:00`.
    *   Key: `("AMS", "PAR", "14:00")`

These are stored as **separate lists of paths** in the system. A shipment assigned to Truck A will never "see" Truck B's volume.

### What if all 3 are the same?
**This is the definition of a Shared Leg.**

If Shipment 1 and Shipment 2 both have `AMS -> PAR` at `08:00`, the engine sees identical keys.
*   **Result**: They are grouped into the **same list** in the `Leg Index`.
*   **Meaning**: They are on the **same physical truck**.
*   **Calculation**: Their volumes are summed together (`Vol S1 + Vol S2`) to determine the total load of that vehicle.

---

## 3. Shared Volume Calculation (The "Magic")

**What is "Shared Volume"?**
In logistics, this is known as **LTL (Less Than Truckload)**.
*   Imagine a bus. You are one passenger.
*   The "Shared Volume" is the total number of people on that bus.
*   Your "Cost Share" is the ticket price divided by the number of people.

In this engine, we calculate this dynamically for every single leg of a journey.

### The Algorithm

The engine checks who is sharing a truck **dynamically**. It does not rely on pre-calculated columns in a CSV.

### The Algorithm

1.  **Index Building**:
    When `data_loader.py` reads the files, every time it sees a Transport Leg, it registers the shipment (`Path`) into the **Leg Index** using the Key described above.

2.  **Lookup**:
    When you ask "What is the shared volume for this leg?", the engine:
    *   Looks up `self.leg_index[("AMS", "PAR", "08:00")]`.
    *   Returns a list of **all** Path objects in that bucket.

3.  **Calculation**:
    It iterates through that list and sums their pallet counts.

### Concrete Example

**Scenario**:
*   **Shipment 1 (S1)**: 5 Pallets. Route: `AMS -> PAR -> ROM`.
*   **Shipment 2 (S2)**: 10 Pallets. Route: `AMS -> PAR -> MAD`.

Both shipments share the first leg (`AMS -> PAR`) leaving at `08:00`.

**Step-by-Step Execution**:
1.  **S1 joins the graph**:
    *   Engine registers S1 to Leg Key `("AMS", "PAR", "08:00")`.
2.  **S2 joins the graph**:
    *   Engine registers S2 to Leg Key `("AMS", "PAR", "08:00")`.

**Query**: "Calculate Cost Share for S1 on Leg 1"

1.  **Total Leg Volume**:
    *   Engine finds [S1, S2] on this leg.
    *   Sum = `5 (S1)` + `10 (S2)` = **15 Pallets**.

2.  **Cost of Leg**:
    *   Let's say the Truck costs **$300**.

3.  **Apportionment (Share %)**:
    *   S1's Share = `5 / 15` = **33.3%**.
    *   S2's Share = `10 / 15` = **66.6%**.

4.  **Final Cost Attribute**:
    *   S1 Cost = `$300 * 0.333` = **$100**.
    *   S2 Cost = `$300 * 0.666` = **$200**.

This happens **instantly** for any leg you inspect in the CLI.

---

## 4. Traffic Ban & Delay Logic

The engine calculates delays based on vehicle type, ensuring "Heavy" vehicles obey bans.

### Logic
1.  **Actual Duration** = `Arrival (CIT)` - `Departure (CPT)`.
2.  **Raw Delay** = `Actual Duration` - `Ideal Travel Time`.
3.  **Ban Check**:
    *   Does the leg use a **Truck** or **Trailer**? (Is it Heavy?)
    *   Is it a **Transport Leg**? (Not a sorter sequence?)
4.  **Result**:
    *   If YES to both: `Ban Delay` = `Raw Delay`.
    *   Otherwise: `Ban Delay` = `0`.

### Example
*   **Leg**: `AMS` -> `BER`.
*   **Ideal Time**: 8 Hours.
*   **Actual Duration**: 34 Hours (Weekend ban?).
*   **Vehicle**: "1 Truck".

**Calculation**:
*   Raw Delay = `34 - 8` = **26 Hours**.
*   Is Heavy? **Yes** (Has 'Truck').
*   **Ban Delay Attributed**: **26 Hours**.

(If this was a small `Van` with 0 Trucks, the delay would be ignored/zeroed out in this specific logic model).
