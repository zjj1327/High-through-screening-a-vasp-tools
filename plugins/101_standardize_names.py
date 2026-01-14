from plugin_base import PluginBase, input_path, input_text
import os
import re
from pathlib import Path


class StandardizeNames101(PluginBase):
    name = "Standardize Names"
    category = "Structure Processing"

    def run(self):
        src_dir = input_path("Enter source directory: ").strip()
        start_number = int(input_text("Enter start number (0 to keep original numbering): ").strip())

        src_path = Path(src_dir)
        if not src_path.exists():
            print(f"[Error] Directory {src_dir} does not exist.")
            return

        counter = start_number
        items = sorted(src_path.iterdir())

        for item in items:
            # ========== 情况 1：.vasp 文件 ==========
            if item.is_file() and item.suffix == ".vasp":
                try:
                    with open(item, "r") as f:
                        lines = f.readlines()
                    if len(lines) < 7:
                        print(f"[Skip] Too few lines in {item}")
                        continue

                    elements = lines[5].split()
                    counts = lines[6].split()
                    if len(elements) != len(counts):
                        print(f"[Skip] Mismatch elements/counts in {item}")
                        continue

                    base_name = "".join(f"{e}{c}" for e, c in zip(elements, counts))

                    # 判断编号方式
                    if start_number == 0:
                        m = re.match(r"^(\d+)", item.stem)
                        if m:
                            num_str = m.group(1)
                            new_name = f"{num_str}_{base_name}.vasp"
                        else:
                            new_name = f"{item.stem}_{base_name}.vasp"
                    else:
                        new_name = f"{counter:04d}_{base_name}.vasp"
                        counter += 1

                    new_path = item.parent / new_name
                    item.rename(new_path)
                    print(f"Renamed file: {item.name} -> {new_name}")

                except Exception as e:
                    print(f"[Error] Failed to process {item}: {e}")

            # ========== 情况 2：子目录 ==========
            elif item.is_dir():
                poscar_file = item / "POSCAR"
                contcar_file = item / "CONTCAR"
                target_file = poscar_file if poscar_file.exists() else contcar_file
                if not target_file.exists():
                    print(f"[Skip] No POSCAR/CONTCAR in {item}")
                    continue

                try:
                    with open(target_file, "r") as f:
                        lines = f.readlines()
                    if len(lines) < 7:
                        print(f"[Skip] Too few lines in {target_file}")
                        continue

                    elements = lines[5].split()
                    counts = lines[6].split()
                    if len(elements) != len(counts):
                        print(f"[Skip] Mismatch elements/counts in {target_file}")
                        continue

                    base_name = "".join(f"{e}{c}" for e, c in zip(elements, counts))

                    # 判断编号方式
                    if start_number == 0:
                        m = re.match(r"^(\d+)", item.name)
                        if m:
                            num_str = m.group(1)
                            new_name = f"{num_str}_{base_name}"
                        else:
                            new_name = f"{item.name}_{base_name}"
                    else:
                        new_name = f"{counter:04d}_{base_name}"
                        counter += 1

                    new_path = item.parent / new_name
                    if new_path.exists():
                        print(f"[Warning] Target folder already exists: {new_name}, skipping.")
                        continue

                    os.rename(item, new_path)
                    print(f"Renamed folder: {item.name} -> {new_name}")

                except Exception as e:
                    print(f"[Error] Failed to process {item}: {e}")
