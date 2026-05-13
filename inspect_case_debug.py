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

    first_res = results[0]
    print(f"Attributes of initial_ray_path: {dir(first_res.initial_ray_path)}")

if __name__ == "__main__":
    main()
