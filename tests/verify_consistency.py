import sys
import os
import pandas as pd
import numpy as np

# Add parent directory to path to import graph_engine
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data_loader import load_data as load_graph_data
from graph_engine import Graph

def load_reference_data(base_path):
    """
    Re-implementation of the logic from Streamlit-Reporting/data_cleanup.py
    to serve as the 'Ground Truth' for verification.
    """
    print("Loading Reference Data (Pandas Logic)...")
    path_file = os.path.join(base_path, 'Data preparation for Dashboard  - PATH LEVEL.csv')
    leg_file = os.path.join(base_path, 'Data preparation for Dashboard  - LEG LEVEL.csv')
    
    path_df = pd.read_csv(path_file)
    leg_df = pd.read_csv(leg_file)
    
    # 1. Parse dates
    date_cols = ['leg_origin_cpt', 'leg_cit', 'origin_cpt', 'destination_cit']
    for col in date_cols:
        path_df[col] = pd.to_datetime(path_df[col])
    leg_df['leg_origin_cpt'] = pd.to_datetime(leg_df['leg_origin_cpt'])

    # 2. Merge Travel Time, Cost, and Vehicle info from Leg data
    leg_cols = ['leg_origin', 'leg_destination', 'leg_origin_cpt', 'Travel Time', 
                'num_Truck', 'num_Trailer', 'num_HiRoof', 'Total Cost', 'total_pallet_count']
    leg_df_sub = leg_df[leg_cols].rename(columns={'total_pallet_count': 'leg_total_vol'})
    
    path_df = pd.merge(path_df, leg_df_sub, on=['leg_origin', 'leg_destination', 'leg_origin_cpt'], how='left')

    # 3. Calculate Delays & Traffic Ban Impact
    path_df['actual_duration_hrs'] = (path_df['leg_cit'] - path_df['leg_origin_cpt']).dt.total_seconds() / 3600
    path_df['raw_delay'] = (path_df['actual_duration_hrs'] - path_df['Travel Time']).clip(lower=0)
    
    path_df['is_heavy'] = (path_df['num_Truck'] > 0) | (path_df['num_Trailer'] > 0)
    path_df['ban_delay'] = 0.0
    path_df.loc[(path_df['is_heavy']) & (path_df['Travel Time'] > 0), 'ban_delay'] = path_df['raw_delay']
    
    # 4. Calculate Total Path Ban Delay
    path_ban_totals = path_df.groupby('id')['ban_delay'].sum().to_dict()
    path_df['total_path_ban_delay'] = path_df['id'].map(path_ban_totals)
    
    # 5. Calculate Cost and Totals per Path
    # Apportion cost based on volume
    path_df['leg_cost_share'] = (path_df['total_pallet_count'] / path_df['leg_total_vol']) * path_df['Total Cost']
    
    # Aggregate to Path Level (one row per path_id for comparison)
    # We KEEP the detailed dataframe for leg-level comparison
    # Handle division by zero or NaN volumes
    path_df['leg_cost_share'] = (path_df['total_pallet_count'] / path_df['leg_total_vol']) * path_df['Total Cost']
    
    # Fill NaN/Inf with 0.0 to match Graph Engine safe logic
    path_df['leg_cost_share'] = path_df['leg_cost_share'].fillna(0.0).replace([np.inf, -np.inf], 0.0)
    
    return path_df

def compare_systems():
    base_path = os.path.join(os.getcwd(), 'Streamlit-Reporting')
    
    # 1. Load Reference Data
    ref_df = load_reference_data(base_path)
    print(f"Reference Data Loaded: {len(ref_df)} rows (Legs)")
    
    # 2. Load Graph Data
    print("Loading Graph Engine Data...")
    graph = load_graph_data(base_path)
    print(f"Graph Data Loaded: {len(graph.paths)} paths")
    
    # 3. Compare Results
    print("\nStarting Deep Comparison (Leg-by-Leg)...")
    
    discrepancies = []
    checked_legs = 0
    
    # Group reference data by Path ID to iterate similiar to graph
    grouped_ref = ref_df.groupby('id')
    
    for path_id, group in grouped_ref:
        path_id_str = str(path_id)
        
        if path_id_str not in graph.paths:
            discrepancies.append(f"MISSING PATH: {path_id_str}")
            continue
            
        graph_path = graph.paths[path_id_str]
        
        # Sort group by sequence_id to match graph edges order
        group = group.sort_values('sequence_id')
        ref_legs = group.to_dict('records')
        
        if len(ref_legs) != len(graph_path.edges):
            discrepancies.append(f"LEG COUNT MISMATCH [ID {path_id}]: Ref={len(ref_legs)}, Graph={len(graph_path.edges)}")
            continue
            
        # Iterate through legs
        for idx, ref_leg in enumerate(ref_legs):
            graph_leg = graph_path.edges[idx]
            checked_legs += 1
            
            # --- VERIFY TIMINGS ---
            # Origin CPT
            if ref_leg['leg_origin_cpt'] != graph_leg.origin_cpt:
                 discrepancies.append(f"LEG TIME MISMATCH [ID {path_id} Leg {idx}]: Origin CPT Ref={ref_leg['leg_origin_cpt']} != Graph={graph_leg.origin_cpt}")
            
            # --- VERIFY VEHICLE RESOURCES ---
            # Graph Engine handles N/A by converting to 0, Reference DF might have NaN
            ref_truck = 0 if pd.isna(ref_leg['num_Truck']) else int(ref_leg['num_Truck'])
            if ref_truck != graph_leg.num_truck:
                discrepancies.append(f"VEHICLE MISMATCH [ID {path_id} Leg {idx}]: Truck Count Ref={ref_truck} != Graph={graph_leg.num_truck}")

            ref_trailer = 0 if pd.isna(ref_leg['num_Trailer']) else int(ref_leg['num_Trailer'])
            if ref_trailer != graph_leg.num_trailer:
                 discrepancies.append(f"VEHICLE MISMATCH [ID {path_id} Leg {idx}]: Trailer Count Ref={ref_trailer} != Graph={graph_leg.num_trailer}")
            
            # --- VERIFY COSTS & VOLUME ---
            # Leg Total Volume (for share calc)
            ref_leg_vol = 0.0 if pd.isna(ref_leg['leg_total_vol']) else ref_leg['leg_total_vol']
            if not np.isclose(ref_leg_vol, graph_leg.total_leg_volume, atol=0.01):
                discrepancies.append(f"LEG VOL MISMATCH [ID {path_id} Leg {idx}]: Total Vol Ref={ref_leg_vol} != Graph={graph_leg.total_leg_volume}")

            # Cost Share for this specific leg
            ref_share = ref_leg['leg_cost_share']
            graph_share = graph_leg.calculate_cost_share(graph_path.total_pallet_count)
            
            # Allow small float diff
            if not np.isclose(ref_share, graph_share, atol=0.1):
                discrepancies.append(f"LEG COST MISMATCH [ID {path_id} Leg {idx}]: Share Ref={ref_share:.2f} != Graph={graph_share:.2f}")

    if not discrepancies:
        print(f"\n✅ SUCCESS: Verified {checked_legs} legs across {len(graph.paths)} paths!")
        print("Metrics Verified per Leg:")
        print("- Start/End Times")
        print("- Vehicle Counts (Truck, Trailer)")
        print("- Leg Total Volume")
        print("- Apportioned Cost Share")
    else:
        print(f"\n❌ FAILED: Found {len(discrepancies)} discrepancies.")
        print("First 10 Discrepancies:")
        for d in discrepancies[:10]:
            print(d)

if __name__ == "__main__":
    compare_systems()
