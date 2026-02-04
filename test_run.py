from data_loader import load_data
import os
import sys

def test_engine():
    base_path = os.path.join(os.getcwd(), 'Streamlit-Reporting')
    print(f"Testing data loading from: {base_path}")
    
    try:
        graph = load_data(base_path)
    except Exception as e:
        print(f"FAILED to load data: {e}")
        sys.exit(1)
        
    print(f"Graph loaded successfully.")
    print(f"Nodes: {len(graph.nodes)}")
    print(f"Paths: {len(graph.paths)}")
    
    if len(graph.paths) == 0:
        print("WARNING: No paths loaded!")
        sys.exit(1)
        
    # Test a sample path calculation
    first_path = list(graph.paths.values())[0]
    print(f"\nSample Path ID: {first_path.id}")
    print(f"Origin: {first_path.origin}")
    print(f"Destination: {first_path.destination}")
    print(f"Transit Time: {first_path.total_transit_time} hrs")
    print(f"Ban Delay: {first_path.total_ban_delay} hrs")
    print(f"Total Cost Share: ${first_path.total_cost_share:.2f}")
    
    print("\nVERIFICATION SUCCESSFUL")

if __name__ == "__main__":
    test_engine()
