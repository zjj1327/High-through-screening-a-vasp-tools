from plugin_base import PluginBase, input_path, input_text
import os, re, subprocess
from pathlib import Path

class BatchGenerateInputs351(PluginBase):
    name = "Batch INCAR/KPOINTS/POTCAR Generation"
    category = "High-throughput Calculation"

    def run(self):
        print("=== Step 2: Generate INCAR, KPOINTS, and POTCAR ===")
        target_dir = input_path("Enter the directory containing structure folders: ").strip()
        target_path = Path(target_dir)

        if not target_path.exists():
            print(f"[Error] Directory {target_dir} not found.")
            return

        # 1. 检查当前目录下的 INCAR.bak
        cwd = Path(os.getcwd())
        while True:
            bak_file = cwd / "INCAR.bak"
            if not bak_file.exists():
                print(f"\n[Error] INCAR.bak not found in {cwd}")
                input("Please create INCAR.bak and press Enter to retry...")
                continue
            
            with open(bak_file) as f:
                bak_lines = f.readlines()
            
            encut_expr = next((line.strip() for line in bak_lines if line.strip().startswith("ENCUT")), None)
            if not encut_expr or not (("ENMAX+" in encut_expr) or ("ENMAX*" in encut_expr)):
                print("\n[Error] INCAR.bak must contain ENCUT = ENMAX+delta or ENMAX*factor")
                input("Fix INCAR.bak and press Enter to retry...")
                continue
            break

        # 2. 获取 KPOINTS 参数
        print("\nChoose KPOINTS generation scheme:")
        print("1) Monkhorst-Pack Scheme\n2) Gamma Scheme\n3) Irreducible K-Points with Gamma Scheme")
        kp_scheme = input_text("Enter choice (1/2/3): ").strip()
        kp_value = input_text("Enter Kmesh-Resolved Value (e.g. 0.03): ").strip()

        # 3. 遍历子文件夹处理
        subdirs = [d for d in target_path.iterdir() if d.is_dir()]
        
        for workdir in sorted(subdirs):
            poscar = workdir / "POSCAR"
            if not poscar.exists():
                print(f"  [Skip] No POSCAR in {workdir.name}")
                continue

            print(f"Processing: {workdir.name}")
            os.chdir(workdir)

            try:
                # 生成 POTCAR (必须先生成 POTCAR 才能获取 ENMAX)
                subprocess.run("printf '101\nSR\n' | vaspkit > /dev/null 2>&1", shell=True, check=True)
                
                # 生成 KPOINTS
                subprocess.run(f"printf '102\n{kp_scheme}\n{kp_value}\n' | vaspkit > /dev/null 2>&1", 
                               shell=True, check=True)

                # 解析 ENMAX 并计算 ENCUT
                enmax = 0.0
                if Path("POTCAR").exists():
                    with open("POTCAR") as f:
                        for line in f:
                            if "ENMAX" in line:
                                val = float(line.split("=")[1].split(";")[0].strip().split()[0])
                                enmax = max(enmax, val)
                
                # 计算逻辑
                encut = 400 # 默认值
                if "ENMAX+" in encut_expr:
                    delta = float(re.findall(r"ENMAX\+([0-9.]+)", encut_expr)[0])
                    encut = int(((enmax + delta) + 9) // 10 * 10)
                elif "ENMAX*" in encut_expr:
                    factor = float(re.findall(r"ENMAX\*([0-9.]+)", encut_expr)[0])
                    encut = int(((enmax * factor) + 9) // 10 * 10)

                # 写入最终 INCAR
                with open("INCAR", "w") as f:
                    for line in bak_lines:
                        if line.strip().startswith("ENCUT"):
                            f.write(f"ENCUT = {encut}\n")
                        else:
                            f.write(line)
                
                print(f"  [Success] Generated all files. ENCUT = {encut}")

            except Exception as e:
                print(f"  [Error] Failed in {workdir.name}: {e}")
            
            os.chdir(cwd)

        input("\nBatch generation finished. Press Enter to return...")

def run():
    plugin = BatchGenerateInputs351()
    plugin.run()