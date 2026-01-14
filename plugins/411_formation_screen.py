from plugin_base import PluginBase, input_path, input_text
from pathlib import Path
import shutil

def parse_range(expr: str):
    expr = expr.strip().replace(" ", "")
    if not (expr.startswith(("(", "[")) and expr.endswith((")", "]"))):
        raise ValueError("Range must start with ( or [ and end with ) or ]")
    include_low = expr[0] == "["
    include_high = expr[-1] == "]"
    body = expr[1:-1]
    if "," not in body:
        raise ValueError("Range must contain a comma, e.g. [-1.0,0.0]")
    low_str, high_str = body.split(",", 1)
    low = float(low_str) if low_str != "" else None
    high = float(high_str) if high_str != "" else None
    return low, high, include_low, include_high

class FormationEnergyScreen411(PluginBase):
    name = "Formation Energy Screening"
    category = "High-throughput Screen"

    def run(self):
        src_dir = input_path("Enter source directory (structures live here): ").strip()
        src_path = Path(src_dir)
        if not src_path.exists():
            print(f"[Error] Source directory {src_dir} does not exist.")
            return

        # dat file: allow user to type path or empty to use src/result/formation_energy.dat
        dat_input = input_path("Enter path to formation_energy.dat (press Enter to use <source>/result/formation_energy.dat): ").strip()
        if dat_input == "":
            dat_path = src_path / "result" / "formation_energy.dat"
        else:
            dat_path = Path(dat_input)
        if not dat_path.exists():
            print(f"[Error] formation_energy.dat not found at: {dat_path}")
            return

        dst_dir = input_path("Enter target directory to save screened items: ").strip()
        dst_path = Path(dst_dir)
        dst_path.mkdir(parents=True, exist_ok=True)

        print("\nEnter threshold range using brackets/parentheses:")
        print("  Examples:")
        print("    [-0.5,0.0)   means -0.5 <= E < 0.0")
        print("    ( ,0.1]      means E <= 0.1")
        print("    (-0.5, )     means E > -0.5\n")
        range_expr = input_text("Enter range: ").strip()
        try:
            low, high, include_low, include_high = parse_range(range_expr)
        except ValueError as e:
            print(f"[Error] {e}")
            return

        # read dat file (skip header if exists)
        selected = []
        try:
            with open(dat_path, "r") as f:
                lines = f.readlines()
            # skip header line if it contains non-numeric in second column
            if lines and any(c.isalpha() for c in lines[0].split()[1]):
                data_lines = lines[1:]
            else:
                data_lines = lines
            for line in data_lines:
                parts = line.strip().split()
                if len(parts) < 2:
                    continue
                sub_id = parts[0]
                try:
                    energy = float(parts[1])
                except:
                    continue
                ok = True
                if low is not None:
                    ok = ok and (energy >= low if include_low else energy > low)
                if high is not None:
                    ok = ok and (energy <= high if include_high else energy < high)
                if ok:
                    selected.append((sub_id, energy))
        except Exception as e:
            print(f"[Error] Failed to read/parse {dat_path}: {e}")
            return

        if not selected:
            print("[Info] No entries match the criteria.")
            return

        # copy matching directories or .vasp files from src_path
        copied = []
        for sub_id, energy in selected:
            # look for directory matches and .vasp file matches at top-level of src_path
            dir_matches = list(src_path.glob(f"{sub_id}_*"))
            file_matches = list(src_path.glob(f"{sub_id}_*.vasp")) + list(src_path.glob(f"{sub_id}.vasp"))
            if not dir_matches and not file_matches:
                print(f"[Warning] No match found for {sub_id} in {src_path}")
                continue
            # copy directories first
            for match in dir_matches:
                if match.is_dir():
                    dst_sub = dst_path / match.name
                    if dst_sub.exists():
                        shutil.rmtree(dst_sub)
                    shutil.copytree(match, dst_sub)
                    copied.append((sub_id, energy, match.name))
                    print(f"Copied dir {match.name} -> {dst_sub}")
            # copy files
            for match in file_matches:
                if match.is_file():
                    dst_file = dst_path / match.name
                    shutil.copy2(match, dst_file)
                    copied.append((sub_id, energy, match.name))
                    print(f"Copied file {match.name} -> {dst_file}")

        # save screening results to result/
        result_dir = Path("result")
        result_dir.mkdir(exist_ok=True)
        ids_file = result_dir / "formation_screened_ids.txt"
        report = dst_path / "formation_screening_report.txt"
        with open(ids_file, "w") as f:
            f.write("ID\tFormation_Energy(eV/atom)\n")
            for sub_id, energy in selected:
                f.write(f"{sub_id}\t{energy:.8f}\n")
        with open(report, "w") as f:
            f.write("Formation Energy Screening Report\n")
            f.write(f"Source: {src_path}\nTarget: {dst_path}\nRange: {range_expr}\n")
            f.write(f"Copied {len(copied)} items\n\n")
            f.write("ID\tEnergy\tItemName\n")
            for sid, energy, name in copied:
                f.write(f"{sid}\t{energy:.8f}\t{name}\n")

        print(f"\n[Done] {len(copied)} items copied. IDs saved to {ids_file}")
