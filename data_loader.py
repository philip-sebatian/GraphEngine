import pandas as pd
from graph_engine import Graph, Node, Edge, Path
import os

def load_data(path_file: str, leg_file: str) -> Graph:
    """
    Loads data from specific CSV files and builds the Graph structure.
    """
    
    # Check if files exist
    if not os.path.exists(path_file):
        raise FileNotFoundError(f"Path file not found: {path_file}")
    if not os.path.exists(leg_file):
        raise FileNotFoundError(f"Leg file not found: {leg_file}")
    
    print(f"Loading files:\nPath: {os.path.basename(path_file)}\nLeg: {os.path.basename(leg_file)}...")
    path_df = pd.read_csv(path_file)
    leg_df = pd.read_csv(leg_file)

    # Date Parsing
    date_cols_path = ['leg_origin_cpt', 'leg_cit', 'origin_cpt', 'destination_cit']
    for col in date_cols_path:
        path_df[col] = pd.to_datetime(path_df[col])
        
    leg_df['leg_origin_cpt'] = pd.to_datetime(leg_df['leg_origin_cpt'])

    graph = Graph()
    
    # We iterate through the PATH df since it links paths to legs.
    # However, we need LEG properties (Cost, Vehicle info) which are in leg_df.
    # We'll merge them first for easier iteration.
    
    leg_cols = ['leg_origin', 'leg_destination', 'leg_origin_cpt', 'Travel Time', 
                'num_Truck', 'num_Trailer', 'num_HiRoof', 'Total Cost', 'total_pallet_count']
    
    # Rename total_pallet_count in leg_df to avoid collision
    leg_df_sub = leg_df[leg_cols].rename(columns={'total_pallet_count': 'leg_total_vol'})
    
    merged_df = pd.merge(path_df, leg_df_sub, on=['leg_origin', 'leg_destination', 'leg_origin_cpt'], how='left')
    
    # Group by Path ID to construct Path objects
    grouped = merged_df.groupby('id')
    
    for path_id, group in grouped:
        # Sort by sequence to ensure correct order
        group = group.sort_values('sequence_id')
        
        # Create Path Object
        first_row = group.iloc[0]
        path_obj = Path(
            id=str(path_id),
            total_pallet_count=first_row['total_pallet_count'],
            origin_cpt=first_row['origin_cpt'],
            destination_cit=first_row['destination_cit']
        )
        
        # Build Edges for this Path
        for _, row in group.iterrows():
            source_node = graph.get_or_create_node(row['leg_origin'])
            target_node = graph.get_or_create_node(row['leg_destination'])
            
            # Unique ID for Edge (Leg) instance
            edge_id = f"{path_id}_{row['sequence_id']}"
            
            edge = Edge(
                id=edge_id,
                source=source_node,
                target=target_node,
                origin_cpt=row['leg_origin_cpt'],
                destination_cit=row['leg_cit'],
                travel_time_ideal=row['Travel Time'] if pd.notna(row['Travel Time']) else 0.0,
                num_truck=row['num_Truck'] if pd.notna(row['num_Truck']) else 0,
                num_trailer=row['num_Trailer'] if pd.notna(row['num_Trailer']) else 0,
                num_hiroof=row['num_HiRoof'] if pd.notna(row['num_HiRoof']) else 0,
                total_cost=row['Total Cost'] if pd.notna(row['Total Cost']) else 0.0,
                total_leg_volume=row['leg_total_vol'] if pd.notna(row['leg_total_vol']) else 0.0
            )
            
            path_obj.add_edge(edge)
            
        graph.add_path(path_obj)
        
    return graph
