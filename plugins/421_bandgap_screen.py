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
        raise ValueError("Range must contain a comma, e.g. [0.5,2.0]")
    low_str, high_str = body.split(",", 1)
    low = float(low_str) if low_str != "" else None
    high = float(high_str) if high_str != "" else None
    return low, high, include_low, include_high

class BandGapScreen412(PluginBase):
    name = "Band Gap Screening"
    category = "High-throughput Screen"

    def run(self):
        src_dir = input_path("Enter source parent directory (contains subdirectories to screen): ").strip()
        src_path = Path(src_dir)
        if not src_path.exists():
            print(f"[Error] Source directory {src_dir} does not exist.")
            return

        dat_input = input_path("Enter path to band_gap.dat (press Enter to use <source>/result/band_gap.dat): ").strip()
        if dat_input == "":
            dat_path = src_path / "result" / "band_gap.dat"
        else:
            dat_path = Path(dat_input)
        if not dat_path.exists():
            print(f"[Error] band_gap.dat not found at: {dat_path}")
            return

        dst_dir = input_path("Enter target directory to save screened subdirectories: ").strip()
        dst_path = Path(dst_dir)
        dst_path.mkdir(parents=True, exist_ok=True)

        print("\nEnter band gap range using brackets/parentheses (e.g. [0.5,2.0) )")
        range_expr = input_text("Enter range: ").strip()
        try:
            low, high, include_low, include_high = parse_range(range_expr)
        except ValueError as e:
            print(f"[Error] {e}")
            return

        selected = []
        try:
            with open(dat_path, "r") as f:
                lines = f.readlines()
            # skip header if present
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
                    gap = float(parts[1])
                except:
                    continue
                ok = True
                if low is not None:
                    ok = ok and (gap >= low if include_low else gap > low)
                if high is not None:
                    ok = ok and (gap <= high if include_high else gap < high)
                if ok:
                    selected.append((sub_id, gap))
        except Exception as e:
            print(f"[Error] Failed to read/parse {dat_path}: {e}")
            return

        if not selected:
            print("[Info] No entries match the criteria.")
            return

        copied = []
        for sub_id, gap in selected:
            # 查找匹配的子目录
            dir_matches = []
            for item in src_path.iterdir():
                if item.is_dir():
                    # 检查目录名是否以 sub_id 开头（支持 sub_id_xxx 格式）
                    if item.name.startswith(f"{sub_id}_") or item.name == sub_id:
                        dir_matches.append(item)
            
            if not dir_matches:
                print(f"[Warning] No directory found for ID {sub_id} in {src_path}")
                continue
            
            # 复制所有匹配的目录
            for match in dir_matches:
                dst_sub = dst_path / match.name
                if dst_sub.exists():
                    shutil.rmtree(dst_sub)
                shutil.copytree(match, dst_sub)
                copied.append((sub_id, gap, match.name))
                print(f"Copied directory {match.name} -> {dst_sub}")

        # save results
        result_dir = Path("result")
        result_dir.mkdir(exist_ok=True)
        ids_file = result_dir / "bandgap_screened_ids.txt"
        report = dst_path / "bandgap_screening_report.txt"
        with open(ids_file, "w") as f:
            f.write("ID\tBandGap(eV)\n")
            for sub_id, gap in selected:
                f.write(f"{sub_id}\t{gap:.8f}\n")
        with open(report, "w") as f:
            f.write("Band Gap Screening Report\n")
            f.write(f"Source: {src_path}\nTarget: {dst_path}\nRange: {range_expr}\n")
            f.write(f"Copied {len(copied)} subdirectories\n\n")
            f.write("ID\tGap\tDirectoryName\n")
            for sid, gap, name in copied:
                f.write(f"{sid}\t{gap:.8f}\t{name}\n")

        print(f"\n[Done] {len(copied)} subdirectories copied. IDs saved to {ids_file}")