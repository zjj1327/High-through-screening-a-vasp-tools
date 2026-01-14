from plugin_base import PluginBase, input_path
from pathlib import Path
import os
import re
import subprocess

class DeformationExtract225(PluginBase):
    name = "Extract Deformation Data"
    category = "Deformation Potential Calculation"

    def run(self):
        # 1. 获取输入源目录
        raw_input = input_path("Enter source directory (e.g., 0028BTE): ").strip()
        parent_path = Path(raw_input).absolute()
        
        if not parent_path.exists():
            print(f"[Error] Directory '{raw_input}' not found.")
            return

        # 2. 定位当前目录的结果保存路径
        base_cwd = Path(os.getcwd())
        result_dir = base_cwd / "result" / "E1"
        result_dir.mkdir(parents=True, exist_ok=True)
        print(f"[*] Scanning source: {parent_path}")
        print(f"[*] Results will be saved to: {result_dir}")

        # 3. 扫描文件夹并分类
        folders = [d for d in parent_path.iterdir() if d.is_dir()]
        data_map = {} # 结构: { 'ID': { 'X': [(strain, Path)], 'Y': [], 'ZERO': Path } }

        for folder in folders:
            name = folder.name
            # 模式 A: 编号_方向_应变 (例如 0028_X_+0.010, 0028_Y_-0.005)
            # 允许应变部分带 + 或 -
            match = re.match(r"^(\d+)_([XY])_([+-]?\d+\.\d+)$", name)
            if match:
                sid, direct, strain = match.groups()
                data_map.setdefault(sid, {}).setdefault(direct, []).append((float(strain), folder))
                continue
            
            # 模式 B: 纯编号 (例如 0028), 作为 0.000 应变基准点
            if re.match(r"^\d+$", name):
                sid = name
                data_map.setdefault(sid, {})['ZERO'] = folder
                continue

        if not data_map:
            print("[Warning] No matching folders found. Check if folder names are like '0028' or '0028_X_+0.003'.")
            return

        # 4. 执行数据提取
        for sid, content in data_map.items():
            zero_folder = content.get('ZERO')
            
            for direct in ['X', 'Y']:
                points = content.get(direct, [])
                if not points and not zero_folder:
                    continue
                
                # 合并 0.000 应变点
                final_points = points.copy()
                if zero_folder:
                    final_points.append((0.0, zero_folder))
                
                # 按应变排序
                final_points.sort(key=lambda x: x[0])

                output_filename = f"{sid}_{direct}-E1.dat"
                output_file = result_dir / output_filename
                print(f"\n[>] Processing {sid} {direct} -> {output_filename}")

                with open(output_file, "w") as f:
                    f.write("Strain\tVBM(eV)\tCBM(eV)\tFermi_Energy(eV)\tVacuum_Level(eV)\n")
                    
                    for strain, folder_path in final_points:
                        print(f"    - Extracting {folder_path.name} (Strain: {strain:+.4f})")
                        res = self.extract_values(folder_path)
                        f.write(f"{strain:+.4f}\t{res['vbm']}\t{res['cbm']}\t{res['fermi']}\t{res['vacuum']}\n")

        print(f"\n[Done] All tasks finished. Check: {result_dir}")

    def extract_values(self, folder_path):
        """调用 vaspkit 911 和 927 并匹配输出"""
        data = {'vbm': "NaN", 'cbm': "NaN", 'fermi': "NaN", 'vacuum': "NaN"}
        
        try:
            # --- 运行 911 提取 VBM, CBM, Fermi ---
            # 使用 shell=True 并通过 echo 传递命令
            proc_911 = subprocess.run(
                "echo 911 | vaspkit", 
                shell=True, cwd=folder_path, capture_output=True, text=True
            )
            out_911 = proc_911.stdout
            
            # 匹配: Eigenvalue of VBM (eV): -0.5806
            vbm = re.search(r"VBM\s*\(eV\)\s*:\s*([\d.-]+)", out_911)
            # 匹配: Eigenvalue of CBM (eV): 0.0586
            cbm = re.search(r"CBM\s*\(eV\)\s*:\s*([\d.-]+)", out_911)
            # 匹配: Fermi Energy (eV): -0.3715
            fermi = re.search(r"Fermi\s*Energy\s*\(eV\)\s*:\s*([\d.-]+)", out_911)
            
            if vbm: data['vbm'] = vbm.group(1)
            if cbm: data['cbm'] = cbm.group(1)
            if fermi: data['fermi'] = fermi.group(1)

            # --- 运行 927 提取 Vacuum Level ---
            proc_927 = subprocess.run(
                "echo 927 | vaspkit", 
                shell=True, cwd=folder_path, capture_output=True, text=True
            )
            out_927 = proc_927.stdout
            
            # 匹配: Vacuum Level (eV): 4.121
            vacuum = re.search(r"Vacuum\s*Level\s*\(eV\)\s*:\s*([\d.-]+)", out_927)
            if vacuum: data['vacuum'] = vacuum.group(1)

        except Exception as e:
            print(f"      [!] Error: {e}")
            
        return data

def run():
    plugin = DeformationExtract225()
    plugin.run()