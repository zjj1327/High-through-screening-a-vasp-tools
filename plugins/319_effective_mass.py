from plugin_base import PluginBase, input_path, input_text
import os
import re
import subprocess
from pathlib import Path

class EffectiveMassCalculation319(PluginBase):
    name = "Effective Mass Calculation"
    category = "High-throughput Calculation"

    def run(self):
        print("=== Effective Mass Calculation ===")

        src_dir = input_path("Enter source parent directory: ").strip()
        src_path = Path(src_dir)
        if not src_path.exists():
            print(f"[Error] Directory {src_dir} does not exist.")
            return

        point_type = input_text("Read VBM or CBM? (v/c): ").strip().lower()
        if point_type not in ['v', 'c']:
            print("[Error] Please enter 'v' for VBM or 'c' for CBM")
            return
        point_name = "VBM" if point_type == 'v' else "CBM"

        print("Enter offset for first path (three numbers, e.g., 0.05 0.05 0):")
        offset1_str = input_text("Offset 1: ").strip()
        print("Enter offset for second path (three numbers, e.g., 0.05 -0.05 0):")
        offset2_str = input_text("Offset 2: ").strip()

        try:
            offset1 = [float(x) for x in offset1_str.split()]
            offset2 = [float(x) for x in offset2_str.split()]
            if len(offset1) != 3 or len(offset2) != 3:
                print("[Error] Please enter exactly three numbers for each offset")
                return
        except ValueError:
            print("[Error] Invalid offset format. Please enter numbers only.")
            return

        template_file = input_path("Enter INPUT.in template file path (or leave empty to use default): ").strip()
        template_path = Path(template_file) if template_file else None
        if template_path and not template_path.exists():
            print(f"[Warning] Template file {template_file} not found, will use default format")
            template_path = None

        run_vaspkit = input_text("Run vaspkit in each subdirectory? (y/n): ").strip().lower()
        run_vaspkit = run_vaspkit == 'y'

        vaspkit_scheme = None
        vaspkit_accuracy = None

        if run_vaspkit:
            print("\nSelect K-points Generation Scheme:")
            print("  1) Monkhorst-Pack Scheme")
            print("  2) Gamma Scheme")
            scheme_choice = input_text("Enter choice (1 or 2): ").strip()
            if scheme_choice not in ['1', '2']:
                print("[Error] Please enter 1 or 2")
                return

            print("\nSelect Accuracy Level:")
            print("  Gamma-Only: 0")
            print("  Low: 0.06~0.04")
            print("  Medium: 0.04~0.03")
            print("  Fine: 0.02-0.01")
            print("  * 0.03-0.04 is Generally Precise Enough!")
            accuracy_input = input_text("Enter accuracy (e.g., 0.03): ").strip()

            try:
                vaspkit_accuracy = float(accuracy_input)
                if vaspkit_accuracy < 0 or vaspkit_accuracy > 0.06:
                    print("[Error] Accuracy should be between 0 and 0.06")
                    return
            except ValueError:
                print("[Error] Invalid accuracy format. Please enter a number.")
                return

            vaspkit_scheme = scheme_choice

        self.process_subdirectories(src_path, point_name, offset1, offset2, template_path, run_vaspkit, vaspkit_scheme, vaspkit_accuracy)
        print(f"\n=== Processing completed ===")

    def process_subdirectories(self, src_path, point_name, offset1, offset2, template_path, run_vaspkit, vaspkit_scheme, vaspkit_accuracy):
        processed_count = 0
        error_count = 0
        vaspkit_count = 0

        for item in src_path.iterdir():
            if item.is_dir():
                print(f"\nProcessing directory: {item.name}")
                try:
                    band_gap_files = list(item.glob("BAND_GAP*"))
                    if not band_gap_files:
                        print(f"  [Skip] No BAND_GAP file found in {item.name}")
                        continue

                    band_gap_file = band_gap_files[0]
                    point_coords = self.read_point_coordinates(band_gap_file, point_name)
                    if not point_coords:
                        print(f"  [Skip] Could not read {point_name} coordinates from {band_gap_file.name}")
                        continue

                    path1_end = self.subtract_coordinates(point_coords, offset1)
                    path2_end = self.subtract_coordinates(point_coords, offset2)

                    self.create_input_file(item, point_coords, path1_end, path2_end, template_path)
                    print(f"  [Success] Created INPUT.in in {item.name}")
                    processed_count += 1

                    if run_vaspkit:
                        if self.run_vaspkit_kpoints(item, vaspkit_scheme, vaspkit_accuracy):
                            vaspkit_count += 1
                            print(f"  [Success] Ran vaspkit K-points generation in {item.name}")
                        else:
                            print(f"  [Warning] Failed to run vaspkit in {item.name}")

                except Exception as e:
                    print(f"  [Error] Failed to process {item.name}: {e}")
                    error_count += 1

        print(f"\n=== Summary ===")
        print(f"Processed directories: {processed_count}")
        print(f"Vaspkit runs: {vaspkit_count}")
        print(f"Errors: {error_count}")

    def read_point_coordinates(self, band_gap_file, point_name):
        try:
            with open(band_gap_file, 'r') as f:
                content = f.read()
            pattern = rf"Location of {point_name}:\s+([\d.-]+)\s+([\d.-]+)\s+([\d.-]+)"
            match = re.search(pattern, content)
            if match:
                coords = [float(match.group(1)), float(match.group(2)), float(match.group(3))]
                print(f"  Found {point_name} coordinates: {coords}")
                return coords
            else:
                print(f"  [Warning] {point_name} coordinates not found in {band_gap_file.name}")
                return None
        except Exception as e:
            print(f"  [Error] Failed to read {band_gap_file}: {e}")
            return None

    def subtract_coordinates(self, coords1, coords2):
        return [round(a - b, 6) for a, b in zip(coords1, coords2)]

    def create_input_file(self, directory, start_coords, path1_end, path2_end, template_path):
        output_file = directory / "INPUT.in"
        if template_path and template_path.exists():
            self.create_from_template(template_path, output_file, start_coords, path1_end, path2_end)
        else:
            self.create_default_input(output_file, start_coords, path1_end, path2_end)

    def create_from_template(self, template_path, output_file, start_coords, path1_end, path2_end):
        try:
            with open(template_path, 'r') as f:
                template_content = f.read()

            path_line1 = f"{start_coords[0]:.6f} {start_coords[1]:.6f} {start_coords[2]:.6f} {path1_end[0]:.6f} {path1_end[1]:.6f} {path1_end[2]:.6f} m->X"
            path_line2 = f"{start_coords[0]:.6f} {start_coords[1]:.6f} {start_coords[2]:.6f} {path2_end[0]:.6f} {path2_end[1]:.6f} {path2_end[2]:.6f} m->Y"

            lines = template_content.split('\n')
            new_lines, path_count = [], 0

            for line in lines:
                if line.strip() and any(c.isalpha() for c in line) and not line.strip().startswith('#'):
                    if path_count == 0:
                        new_lines.append(path_line1)
                        path_count += 1
                    elif path_count == 1:
                        new_lines.append(path_line2)
                        path_count += 1
                    else:
                        new_lines.append(line)
                else:
                    new_lines.append(line)

            modified_content = '\n'.join(new_lines)
            with open(output_file, 'w') as f:
                f.write(modified_content)

        except Exception as e:
            print(f"  [Warning] Failed to use template, using default format: {e}")
            self.create_default_input(output_file, start_coords, path1_end, path2_end)

    def create_default_input(self, output_file, start_coords, path1_end, path2_end):
        content = f"""1 
6
0.015
2
{start_coords[0]:.6f} {start_coords[1]:.6f} {start_coords[2]:.6f} {path1_end[0]:.6f} {path1_end[1]:.6f} {path1_end[2]:.6f} m->X
{start_coords[0]:.6f} {start_coords[1]:.6f} {start_coords[2]:.6f} {path2_end[0]:.6f} {path2_end[1]:.6f} {path2_end[2]:.6f} m->Y
"""
        with open(output_file, 'w') as f:
            f.write(content)

    def run_vaspkit_kpoints(self, directory, scheme, accuracy):
        """
        运行 vaspkit 912 功能生成 KPOINTS 文件
        """
        try:
            original_cwd = os.getcwd()
            os.chdir(directory)
            
            # 检查 vaspkit 是否可用
            result = subprocess.run(['which', 'vaspkit'], capture_output=True, text=True)
            if result.returncode != 0:
                print(f"    [Error] vaspkit not found in PATH")
                os.chdir(original_cwd)
                return False

            # 检查必要文件是否存在
            required_files = ['POSCAR', 'INPUT.in']
            for file in required_files:
                if not Path(file).exists():
                    print(f"    [Error] Required file {file} not found in {directory}")
                    os.chdir(original_cwd)
                    return False

            # 使用更可靠的方式运行 vaspkit 912
            # 方法1: 使用 echo 管道
            cmd = f"echo -e '912\\n{scheme}\\n{accuracy}\\n' | vaspkit"
            print(f"    Running vaspkit 912 with scheme {scheme}, accuracy {accuracy}")
            
            # 运行 vaspkit
            process = subprocess.run(cmd, shell=True, capture_output=True, text=True, executable='/bin/bash')
            
            if process.returncode != 0:
                print(f"    [Error] vaspkit failed with return code {process.returncode}")
                print(f"    stderr: {process.stderr}")
                
                # 方法2: 如果方法1失败，尝试使用文件输入
                print("    Trying alternative method...")
                with open('vaspkit_input.txt', 'w') as f:
                    f.write(f"912\n{scheme}\n{accuracy}\n")
                
                process = subprocess.run('vaspkit < vaspkit_input.txt', shell=True, capture_output=True, text=True)
                
                # 清理临时文件
                if Path('vaspkit_input.txt').exists():
                    Path('vaspkit_input.txt').unlink()
            
            # 检查是否生成了 KPOINTS 文件
            kpoints_file = Path("KPOINTS")
            if kpoints_file.exists():
                print(f"    ✓ Successfully generated KPOINTS file")
                
                # 可选：显示 KPOINTS 文件的前几行
                try:
                    with open(kpoints_file, 'r') as f:
                        lines = f.readlines()[:10]  # 只显示前10行
                    print(f"    KPOINTS preview:")
                    for line in lines:
                        print(f"      {line.rstrip()}")
                except:
                    pass
                    
                os.chdir(original_cwd)
                return True
            else:
                print(f"    [Error] KPOINTS file was not generated")
                print(f"    vaspkit stdout: {process.stdout}")
                print(f"    vaspkit stderr: {process.stderr}")
                os.chdir(original_cwd)
                return False

        except Exception as e:
            print(f"    [Error] Failed to run vaspkit: {e}")
            import traceback
            traceback.print_exc()
            os.chdir(original_cwd)
            return False