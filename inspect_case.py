import sys
from pathlib import Path

sys.path.append('experiments/test_step1/c_pseudo_bending_and_snell')
from run_case_visualizer import run_case

def main():
    case_path = Path('experiments/test_step1/c_pseudo_bending_and_snell/cases/conrad_boundary_source_branch_split.json')
    result_obj = run_case(case_path)
    
    if hasattr(result_obj, 'candidate_results'):
        results = result_obj.candidate_results
    else:
        results = result_obj

    print(f"Seed index order in run_case results: {[c.candidate_name for c in results]}")
    
    for c_res in results:
        if c_res.candidate_name.startswith('P via Conrad'):
            num_snapshots = len(c_res.snapshots)
            
            print(f"--- Candidate: {c_res.candidate_name} ---")
            print(f"initial_ray_path points: {c_res.initial_ray_path.ray_path}")
            print(f"final_ray_path points: {c_res.final_ray_path.ray_path}")
            print(f"final stop_reason: {c_res.stop_reason}")
            print(f"final_objective_residual: {c_res.final_objective_residual}")
            print(f"converged: {c_res.converged}")
            print(f"number of snapshots: {num_snapshots}")
            print()

if __name__ == "__main__":
    main()
