from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, IntPrompt
from rich.layout import Layout
from rich import box
from rich.markdown import Markdown

from data_loader import load_data
from graph_engine import Graph, Path

import sys
import os

# TUI Constants
CONSOLE = Console()

def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

def display_header():
    CONSOLE.print(Panel.fit(
        "[bold cyan]🕸️  Logistics Graph Engine TUI[/bold cyan]\n"
        "[dim]Powered by Python & Rich[/dim]",
        box=box.ROUNDED
    ))

def select_route(graph: Graph):
    # Get Origins
    origins = sorted(list(set(p.origin for p in graph.paths.values())))
    
    CONSOLE.print("\n[bold]Select Origin:[/bold]")
    for idx, origin in enumerate(origins, 1):
        CONSOLE.print(f"{idx}. {origin}")
    
    try:
        origin_idx = IntPrompt.ask("Enter Origin Number", choices=[str(i) for i in range(1, len(origins)+1)])
        selected_origin = origins[origin_idx - 1]
    except KeyboardInterrupt:
        sys.exit()

    # Get Destinations
    destinations = sorted(list(set(p.destination for p in graph.paths.values() if p.origin == selected_origin)))
    
    CONSOLE.print(f"\n[bold]Select Destination (from {selected_origin}):[/bold]")
    for idx, dest in enumerate(destinations, 1):
        CONSOLE.print(f"{idx}. {dest}")
        
    try:
        dest_idx = IntPrompt.ask("Enter Destination Number", choices=[str(i) for i in range(1, len(destinations)+1)])
        selected_dest = destinations[dest_idx - 1]
    except KeyboardInterrupt:
        sys.exit()
        
    return selected_origin, selected_dest

def display_path_details(path: Path):
    
    # 1. Summary Metrics
    grid = Table.grid(expand=True)
    grid.add_column()
    grid.add_column(justify="right")
    
    # Calculate Metrics
    transit_time = path.total_transit_time
    ban_delay = path.total_ban_delay
    cost_share = path.total_cost_share
    
    summary_table = Table(title="Path Summary", box=box.SIMPLE)
    summary_table.add_column("Metric", style="cyan")
    summary_table.add_column("Value", style="bold white")
    
    summary_table.add_row("Route", f"{path.origin} ➔ {path.destination}")
    summary_table.add_row("Path Type", f"[{'green' if path.purity_type == 'Direct' else 'yellow'}]{path.purity_type}[/]")
    summary_table.add_row("Total Transit Time", f"{transit_time:.2f} hrs")
    
    delay_str = f"{ban_delay:.2f} hrs"
    if ban_delay > 0:
        delay_str = f"[red]{delay_str}[/red]"
    summary_table.add_row("Traffic Ban Delay", delay_str)
    
    summary_table.add_row("Total Cost Share", f"${cost_share:,.2f}")
    summary_table.add_row("Pallet Volume", f"{path.total_pallet_count:.5f}")

    CONSOLE.print(Panel(summary_table, title=f"Path ID: {path.id}", expand=False))

    # 2. Leg Details
    leg_table = Table(title="Leg Breakdown", box=box.MINIMAL_DOUBLE_HEAD)
    leg_table.add_column("Type", style="dim")
    leg_table.add_column("Origin ➔ Dest")
    leg_table.add_column("Dep Time")
    leg_table.add_column("Arr Time")
    leg_table.add_column("Duration")
    leg_table.add_column("Ban Delay", style="red")
    leg_table.add_column("Cost Share", justify="right")
    
    for edge in path.edges:
        # Format Vehicle Resource String
        if edge.is_transport_leg:
            v_parts = []
            if edge.num_truck > 0: v_parts.append(f"{edge.num_truck} Truck")
            if edge.num_trailer > 0: v_parts.append(f"{edge.num_trailer} Trailer")
            if edge.num_hiroof > 0: v_parts.append(f"{edge.num_hiroof} HiRoof")
            
            v_str = ", ".join(v_parts) if v_parts else "Van/Other"
            leg_type = f"🚛 {v_str}"
        else:
            leg_type = "🔄 Sort"
            
        route_str = f"{edge.source.name} ➔ {edge.target.name}"
        
        dep_str = edge.origin_cpt.strftime("%H:%M %d-%b")
        arr_str = edge.destination_cit.strftime("%H:%M %d-%b")
        
        dur_str = f"{edge.actual_duration:.1f}h"
        
        delay = edge.ban_delay
        delay_disp = f"+{delay:.1f}h" if delay > 0 else "-"
        
        c_share = edge.calculate_cost_share(path.total_pallet_count)
        cost_disp = f"${c_share:.2f}"
        
        leg_table.add_row(leg_type, route_str, dep_str, arr_str, dur_str, delay_disp, cost_disp)

    CONSOLE.print(leg_table)
    
    # --- CRITICAL PATH INSIGHT ---
    critical_legs = path.get_critical_legs()
    if critical_legs:
        crit_panel = Table.grid(expand=True)
        crit_panel.add_column()
        crit_panel.add_row("[bold red]🔥 Critical Path / Bottlenecks detected:[/bold red]")
        for c in critical_legs:
            reason = "Delay" if c.ban_delay > 0 else "Longest Leg"
            crit_panel.add_row(f"• {c.source.name}➔{c.target.name} ({reason}: {c.ban_delay if c.ban_delay > 0 else c.actual_duration:.1f}h)")
        CONSOLE.print(Panel(crit_panel, border_style="red"))
    # -----------------------------
    
    # --- DIJKSTRA COMPARISON ---
    try:
        shortest = path.edges[0].source.name  # Access graph via an edge? No backref.
        # We need the graph object here. We'll return the shortest path data to the caller 
        # or calculate it in main loop. Better in main loop.
        pass 
    except:
        pass
    # ---------------------------

    return [edge for edge in path.edges if edge.is_transport_leg]

    return [edge for edge in path.edges if edge.is_transport_leg]
    
    return [edge for edge in path.edges if edge.is_transport_leg]

def inspect_leg_shared_volume(graph: Graph, edge: Edge):
    shared_paths = graph.get_shared_paths_on_edge(edge)
    total_vol = graph.calculate_total_volume_on_edge(edge)
    
    CONSOLE.print(Panel(f"[bold]Leg:[/bold] {edge.source.name} ➔ {edge.target.name}\n[bold]Time:[/bold] {edge.origin_cpt}", title="Shared Volume Analysis", border_style="green"))
    CONSOLE.print(f"Calculated Total Volume (Graph Sum): [bold]{total_vol:.5f}[/bold] Pallets")
    
    table = Table(box=box.SIMPLE_HEAD)
    table.add_column("Path ID", style="cyan")
    table.add_column("Route")
    table.add_column("Pallets", justify="right")
    table.add_column("Share %", justify="right")
    
    # Sort by volume descending
    shared_paths.sort(key=lambda p: p.total_pallet_count, reverse=True)
    
    for p in shared_paths:
        share_pct = (p.total_pallet_count / total_vol * 100) if total_vol > 0 else 0
        is_current = " (Current)" if p.edges[0].id.split('_')[0] == edge.id.split('_')[0] else "" 
        
        table.add_row(
            f"{p.id}{is_current}",
            f"{p.origin} ➔ {p.destination}",
            f"{p.total_pallet_count:.5f}",
            f"{share_pct:.1f}%"
        )
            
    CONSOLE.print(table)
    Prompt.ask("\nPress Enter to return...")

def show_network_stats(graph: Graph):
    """Displays Network Centrality Statistics."""
    clear_screen()
    display_header()
    CONSOLE.print("[bold]📊 Network Centrality Analysis[/bold] (Weighted by Volume)")
    
    stats = graph.calculate_degree_centrality()
    
    table = Table(box=box.SIMPLE)
    table.add_column("Rank", style="dim")
    table.add_column("Node (Hub)", style="cyan")
    table.add_column("Flow Volume", justify="right")
    table.add_column("Connections (Degree)", justify="right")
    
    for idx, row in enumerate(stats[:10], 1):
        table.add_row(
            str(idx),
            row['node'],
            f"{row['volume']:,.0f}",
            str(row['degree'])
        )
    
    CONSOLE.print(table)
    CONSOLE.print("[dim]Top 10 Nodes shown.[/dim]")
    Prompt.ask("\nPress Enter to return...")

def main():
    clear_screen()
    display_header()
    
    data_dir = os.path.join(os.getcwd(), "Streamlit-Reporting")
    if not os.path.exists(data_dir):
        CONSOLE.print(f"[bold red]Error:[/bold red] Directory not found: {data_dir}")
        return

    # --- FILE SELECTION ---
    csv_files = [f for f in os.listdir(data_dir) if f.casefold().endswith('.csv')]
    
    if not csv_files:
        CONSOLE.print(f"[bold red]Error:[/bold red] No CSV files found in {data_dir}")
        return

    CONSOLE.print(f"\n[bold]📂 Found {len(csv_files)} CSV files in {data_dir}[/bold]")
    for idx, f in enumerate(csv_files, 1):
        CONSOLE.print(f"{idx}. {f}")
        
    # Select Path Level File
    CONSOLE.print("\n[bold cyan]Select PATH LEVEL File (Shipments):[/bold cyan]")
    p_idx = IntPrompt.ask("Enter Number", choices=[str(i) for i in range(1, len(csv_files)+1)])
    path_file = os.path.join(data_dir, csv_files[p_idx-1])
    
    # Select Leg Level File
    CONSOLE.print("\n[bold cyan]Select LEG LEVEL File (Trucks):[/bold cyan]")
    # Suggest "Leg" if possible or just let user pick
    l_idx = IntPrompt.ask("Enter Number", choices=[str(i) for i in range(1, len(csv_files)+1)])
    leg_file = os.path.join(data_dir, csv_files[l_idx-1])
    # ----------------------

    with CONSOLE.status("[bold green]Loading Graph Data...[/bold green]"):
        try:
            graph = load_data(path_file, leg_file)
        except Exception as e:
            CONSOLE.print(f"[bold red]Error Loading Data:[/bold red] {e}")
            return

    CONSOLE.print(f"[green]✓ Data Loaded![/green] {len(graph.nodes)} Nodes, {len(graph.paths)} Paths")
    
    while True:
        # Main Menu
        CONSOLE.print("\n[bold]Main Menu:[/bold]")
        CONSOLE.print("1. 🔍 Route Analysis (Path Finding)")
        CONSOLE.print("2. 📊 Network Statistics (Centrality)")
        CONSOLE.print("3. ❌ Exit")
        
        mode = Prompt.ask("Select Mode", choices=["1", "2", "3"])
        
        if mode == "3":
            break
            
        if mode == "2":
            show_network_stats(graph)
            continue
            
        # Mode 1: Route Analysis (original logic)
        try:
            origin, dest = select_route(graph)
            
            paths = graph.get_paths_by_route(origin, dest)
            
            if not paths:
                CONSOLE.print("[red]No paths found separately for this route.[/red]")
                continue

            # Path Selection
            if len(paths) > 1:
                CONSOLE.print(f"\n[bold]Found {len(paths)} paths for this route. Select specific departure:[/bold]")
                for idx, p in enumerate(paths, 1):
                    start = p.origin_cpt.strftime("%Y-%m-%d %H:%M") if p.origin_cpt else "N/A"
                    CONSOLE.print(f"{idx}. Departs: {start} | Dur: {p.total_transit_time:.1f}h | Cost: ${p.total_cost_share:.2f}")
                
                p_idx = IntPrompt.ask("Select Path", choices=[str(i) for i in range(1, len(paths)+1)])
                selected_path = paths[p_idx - 1]
            else:
                selected_path = paths[0]

            while True:
                clear_screen()
                display_header()
                CONSOLE.print(f"[bold]📍 Analysis: {origin} ➔ {dest}[/bold]")
                transport_edges = display_path_details(selected_path)
                
                # --- SHOW OPTIMAL PATH COMPARISON (DIJKSTRA) ---
                try:
                    optimal = graph.find_shortest_path_dijkstra(origin, dest)
                    if optimal:
                        opt_time = optimal['transit_time']
                        actual_time = selected_path.total_transit_time
                        diff = actual_time - opt_time
                        
                        opt_panel = Table.grid(expand=True)
                        opt_panel.add_column()
                        opt_panel.add_row(f"[bold blue]🧠 Route Optimization (Dijkstra):[/bold blue]")
                        opt_panel.add_row(f"Theoretical Fastest Route: [bold]{' ➔ '.join(optimal['path'])}[/bold]")
                        opt_panel.add_row(f"Optimal Time: {opt_time:.2f} hrs")
                        
                        if diff > 1.0:
                            opt_panel.add_row(f"Inefficiency Gap: [red]+{diff:.2f} hrs[/red] vs Optimal")
                        else:
                            opt_panel.add_row(f"Inefficiency Gap: [green]Optimal[/green]")
                            
                        CONSOLE.print(Panel(opt_panel, border_style="blue"))
                except Exception as e:
                    pass # Fail silently if graph/algo error
                # -----------------------------------------------
                
                CONSOLE.print("\n[dim]Options:[/dim]")
                CONSOLE.print("1. [bold]Inspect Shared Volumes[/bold] (Drill down into a leg)")
                CONSOLE.print("2. Back to Route Selection")
                
                choice = Prompt.ask("Select Option", choices=["1", "2"])
                
                if choice == "2":
                    break
                    
                if choice == "1":
                    if not transport_edges:
                        CONSOLE.print("[yellow]No transport legs to inspect.[/yellow]")
                        continue
                        
                    CONSOLE.print("\n[bold]Select Leg to Inspect:[/bold]")
                    for i, edge in enumerate(transport_edges, 1):
                        CONSOLE.print(f"{i}. {edge.source.name} ➔ {edge.target.name} ({edge.origin_cpt})")
                        
                    l_idx = IntPrompt.ask("Enter Leg Number", choices=[str(i) for i in range(1, len(transport_edges)+1)])
                    target_leg = transport_edges[l_idx - 1]
                    
                    inspect_leg_shared_volume(graph, target_leg)
            
            if not Prompt.ask("\nAnalyze another route? (y/n)", choices=["y", "n"]) == "y":
                # Returns to main menu loop
                continue
            
            clear_screen()
            
        except KeyboardInterrupt:
            break
            
    CONSOLE.print("\n[bold cyan]Goodbye![/bold cyan]")

if __name__ == "__main__":
    main()
