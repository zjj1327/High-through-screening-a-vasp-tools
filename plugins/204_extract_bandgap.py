from plugin_base import PluginBase, input_path
from pathlib import Path
import subprocess


class ExtractBandGap204(PluginBase):
    name = "Extract Band Gap"
    category = "File Extraction"

    def run(self):
        parent_dir = input_path("Enter parent directory: ").strip()
        parent_path = Path(parent_dir)
        if not parent_path.exists():
            print(f"[Error] Directory {parent_dir} does not exist.")
            return

        result_dir = Path("result")
        result_dir.mkdir(exist_ok=True)
        output_file = result_dir / "band_gap.dat"

        results = []
        for sub in sorted(parent_path.iterdir()):
            if not sub.is_dir():
                continue

            bandgap_file = sub / "BAND_GAP"

            # 调用 vaspkit 211
            try:
                subprocess.run(
                    ["vaspkit"],
                    input="211\n".encode(),
                    cwd=sub,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=True,
                )
            except Exception as e:
                print(f"[Warning] Failed to run vaspkit in {sub.name}: {e}")
                continue

            if not bandgap_file.exists():
                print(f"[Warning] BAND_GAP not found in {sub.name}")
                continue

            try:
                with open(bandgap_file, "r") as f:
                    lines = f.readlines()
                if len(lines) < 2:
                    print(f"[Warning] BAND_GAP too short in {sub.name}")
                    continue

                # 解析带隙
                firstline = lines[0].strip().lower()
                gap_line = lines[1].strip()
                try:
                    gap = float(gap_line.split(":")[-1].strip())
                except ValueError:
                    gap = 0.0

                # 判定类型
                if "direct" in firstline:
                    t = 0
                elif "indirect" in firstline:
                    t = 1
                elif "metal" in firstline:
                    t = -1
                else:
                    t = -1  # 默认当作金属

                sub_id = sub.name.split("_")[0]  # 只取编号
                results.append((sub_id, gap, t))
                print(f"{sub_id}: {gap:.8f} eV | Type {t}")

            except Exception as e:
                print(f"[Error] Failed to parse BAND_GAP in {sub.name}: {e}")
                continue

        # 写 band_gap.dat
        if results:
            with open(output_file, "w") as f:
                f.write("ID\tBandGap(eV)\tType\n")
                for sub_id, gap, t in results:
                    f.write(f"{sub_id}\t{gap:.8f}\t{t}\n")
            print(f"\n[Done] Results saved to {output_file}")
        else:
            print("[Info] No results extracted.")
