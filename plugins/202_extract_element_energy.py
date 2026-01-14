from plugin_base import PluginBase, input_path
import re
from pathlib import Path


class ExtractElementEnergy202(PluginBase):
    name = "Extract Elemental Energies"
    category = "File Extraction"

    def run(self):
        parent_dir = input_path("Enter parent directory: ").strip()
        parent_path = Path(parent_dir)
        if not parent_path.exists():
            print(f"[Error] Directory {parent_dir} does not exist.")
            return

        results = {}

        for sub in parent_path.iterdir():
            if not sub.is_dir():
                continue

            poscar = sub / "POSCAR"
            outcar = sub / "OUTCAR"
            if not poscar.exists() or not outcar.exists():
                print(f"[Warning] Skipping {sub.name}, missing POSCAR/OUTCAR")
                continue

            # 读取原子数
            try:
                with open(poscar, "r") as f:
                    lines = f.readlines()
                element_line = lines[5].split()
                count_line = lines[6].split()
                if len(element_line) != 1 or len(count_line) != 1:
                    print(f"[Warning] {sub.name} is not a single-element POSCAR")
                    continue
                element = element_line[0].capitalize()
                count = int(count_line[0])
            except Exception as e:
                print(f"[Error] Failed to parse POSCAR in {sub}: {e}")
                continue

            # 读取 OUTCAR TOTEN（最后一次出现的）
            toten = None
            with open(outcar, "r", errors="ignore") as f:
                for line in f:
                    match = re.search(r"free\s+energy\s+TOTEN\s+=\s+([-\d.]+)", line)
                    if match:
                        toten = float(match.group(1))
            if toten is None:
                print(f"[Error] TOTEN not found in {outcar}")
                continue

            # 计算能量/原子
            energy_per_atom = toten / count
            results[element] = energy_per_atom
            print(f"{element}: {energy_per_atom:.8f} eV/atom")

        # 保存结果
        if results:
            output_file = Path("element_energy.dat")
            with open(output_file, "w") as f:
                for elem, energy in sorted(results.items()):
                    f.write(f"{elem:<3} {energy:.8f}\n")
            print(f"\n[Done] Results saved to {output_file}")
