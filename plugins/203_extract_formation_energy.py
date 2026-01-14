from plugin_base import PluginBase, input_path
import re
from pathlib import Path


class ExtractFormationEnergy202(PluginBase):
    name = "Extract Formation Energies"
    category = "File Extraction"

    def run(self):
        parent_dir = input_path("Enter parent directory: ").strip()
        parent_path = Path(parent_dir)
        if not parent_path.exists():
            print(f"[Error] Directory {parent_dir} does not exist.")
            return

        # 检查能量表
        energy_file = Path("element_energy.dat")
        if not energy_file.exists():
            print("[Error] element_energy.dat not found in current directory.")
            return

        # 读取元素能量表
        element_energies = {}
        with open(energy_file, "r") as f:
            for line in f:
                parts = line.split()
                if len(parts) != 2:
                    continue
                element = parts[0].capitalize()
                try:
                    energy = float(parts[1])
                    element_energies[element] = energy
                except ValueError:
                    continue

        results = {}
        for sub in parent_path.iterdir():
            if not sub.is_dir():
                continue

            contcar = sub / "CONTCAR"
            outcar = sub / "OUTCAR"
            if not contcar.exists() or not outcar.exists():
                continue

            # 读取元素和数量
            try:
                with open(contcar, "r") as f:
                    lines = f.readlines()
                element_line = lines[5].split()
                count_line = lines[6].split()
                elements = {
                    e.capitalize(): int(c) for e, c in zip(element_line, count_line)
                }
                total_atoms = sum(elements.values())
            except Exception as e:
                print(f"[Error] Failed to parse {contcar}: {e}")
                continue

            # 读取 OUTCAR TOTEN（最后一个）
            toten = None
            with open(outcar, "r", errors="ignore") as f:
                for line in f:
                    match = re.search(r"free energy\s+TOTEN\s+=\s+([-\d.]+)", line)
                    if match:
                        toten = float(match.group(1))
            if toten is None:
                print(f"[Error] TOTEN not found in {outcar}")
                continue

            # 计算结合能 / 形成能
            element_sum = 0.0
            for element, count in elements.items():
                if element in element_energies:
                    element_sum += element_energies[element] * count
                else:
                    print(f"[Warning] Element {element} not in element_energy.dat")
            formation_energy = (toten - element_sum) / total_atoms
            results[sub.name.split("_")[0]] = formation_energy  # 只保留编号

            print(f"{sub.name.split('_')[0]}: {formation_energy:.8f}")

        # 保存结果
        if results:
            result_dir = Path("result")
            result_dir.mkdir(exist_ok=True)
            output_file = result_dir / "formation_energy.dat"
            with open(output_file, "w") as f:
                f.write("ID\tFormation_Energy(eV/atom)\n")
                for name, value in sorted(results.items()):
                    f.write(f"{name}\t{value:.8f}\n")
            print(f"\n[Done] Results saved to {output_file}")
