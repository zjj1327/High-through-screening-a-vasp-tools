from plugin_base import PluginBase, input_path
from pathlib import Path
import os
import re
import subprocess
import numpy as np

class DeformationExtract225(PluginBase):
    name = "Extract Deformation Data"
    category = "Deformation Potential Calculation"

    def run(self):
        # 1. 获取输入源目录
        raw_input = input_path("Enter source directory: ").strip()
        parent_path = Path(raw_input).absolute()
        if not parent_path.exists():
            print(f"[Error] Directory '{raw_input}' not found.")
            return

        # 2. 准备输出目录
        result_dir = Path(os.getcwd()) / "result" / "E1"
        result_dir.mkdir(parents=True, exist_ok=True)

        # 3. 扫描文件夹并按 ID 分组
        folders = [d for d in parent_path.iterdir() if d.is_dir()]
        data_map = {}
        for folder in folders:
            name = folder.name
            match = re.match(r"^(\d+)_([XY])_([+-]?\d+\.\d+)$", name)
            if match:
                sid, direct, strain = match.groups()
                data_map.setdefault(sid, {}).setdefault(direct, []).append((float(strain), folder))
            elif re.match(r"^\d+$", name):
                data_map.setdefault(name, {})['ZERO'] = folder

        # 4. 遍历处理每个 ID
        for sid, content in data_map.items():
            zero_folder = content.get('ZERO')
            if not zero_folder:
                print(f"[Warning] Base folder for ID {sid} not found. Skipping.")
                continue

            # 从基准文件夹解析 VBM/CBM 索引和 K 点
            base_info = self.parse_base_eigenval(zero_folder / "EIGENVAL")
            if not base_info: continue

            for direct in ['X', 'Y']:
                points = content.get(direct, [])
                if not points: continue
                
                all_points = points + [(0.0, zero_folder)]
                all_points.sort(key=lambda x: x[0])

                results_list = []
                for strain, f_path in all_points:
                    print(f"[*] Processing {f_path.name}")
                    # 提取该文件夹在特定K点的能级
                    vbm_e, cbm_e = self.get_energy_at_k(f_path / "EIGENVAL", base_info)
                    # 提取真空能级
                    vacuum = self.extract_vacuum(f_path)
                    
                    results_list.append({
                        'strain': strain,
                        'vbm': vbm_e,
                        'cbm': cbm_e,
                        'vacuum': vacuum,
                        'vbm_aligned': vbm_e - vacuum if vbm_e != "NaN" and vacuum != "NaN" else None,
                        'cbm_aligned': cbm_e - vacuum if cbm_e != "NaN" and vacuum != "NaN" else None
                    })

                # 进行拟合并保存文件
                self.save_and_fit(sid, direct, results_list, result_dir)

    def parse_base_eigenval(self, file_path):
        """解析基准 EIGENVAL，确定带索引和 K 点坐标"""
        if not file_path.exists(): return None
        with open(file_path, 'r') as f:
            lines = f.readlines()

        # 获取能带数和 K 点数
        try:
            parts = lines[5].split()
            num_kpts, num_bands = int(parts[1]), int(parts[2])
        except: return None

        # 1. 确定 VB 和 CB 索引 (基于第一个 K 点的占据数变化)
        vb_idx, cb_idx = -1, -1
        start_line = 8
        for i in range(num_bands):
            occ = float(lines[start_line + i].split()[2])
            if occ < 0.5:
                cb_idx = i + 1
                vb_idx = i
                break
        
        # 2. 寻找全局 VBM 和 CBM 的 K 点
        kpts_data = []
        for ik in range(num_kpts):
            k_line_idx = 7 + ik * (num_bands + 2)
            k_coords = [float(x) for x in lines[k_line_idx].split()[:3]]
            vb_energy = float(lines[k_line_idx + vb_idx].split()[1])
            cb_energy = float(lines[k_line_idx + cb_idx].split()[1])
            kpts_data.append({'coords': k_coords, 'vb_e': vb_energy, 'cb_e': cb_energy})

        vbm_k = max(kpts_data, key=lambda x: x['vb_e'])
        cbm_k = min(kpts_data, key=lambda x: x['cb_e'])

        return {
            'vb_idx': vb_idx, 'cb_idx': cb_idx,
            'vbm_k_coords': vbm_k['coords'], 'cbm_k_coords': cbm_k['coords']
        }

    def get_energy_at_k(self, file_path, base_info):
        """在 deformed 文件夹中找到对应 K 点的能量"""
        if not file_path.exists(): return "NaN", "NaN"
        with open(file_path, 'r') as f:
            lines = f.readlines()

        num_bands = int(lines[5].split()[2])
        vbm_e, cbm_e = "NaN", "NaN"

        def k_match(c1, c2):
            return all(round(a, 2) == round(b, 2) for a, b in zip(c1, c2))

        for i in range(7, len(lines), num_bands + 2):
            parts = lines[i].split()
            if len(parts) < 3: continue
            current_k = [float(x) for x in parts[:3]]
            
            if k_match(current_k, base_info['vbm_k_coords']):
                vbm_e = float(lines[i + base_info['vb_idx']].split()[1])
            if k_match(current_k, base_info['cbm_k_coords']):
                cbm_e = float(lines[i + base_info['cb_idx']].split()[1])
        
        return vbm_e, cbm_e

    def extract_vacuum(self, folder_path):
        """提取真空能级 (927)"""
        out = subprocess.run("echo 927 | vaspkit", shell=True, cwd=folder_path, capture_output=True, text=True).stdout
        m = re.search(r"Vacuum Level\s*\(eV\)\s*:\s*([\d.-]+)", out)
        return float(m.group(1)) if m else "NaN"

    def save_and_fit(self, sid, direct, data, res_dir):
        output_file = res_dir / f"{sid}_{direct}-E1.dat"
        
        # 准备拟合数据
        strains = [d['strain'] for d in data if d['vbm_aligned'] is not None]
        v_aligned = [d['vbm_aligned'] for d in data if d['vbm_aligned'] is not None]
        c_aligned = [d['cbm_aligned'] for d in data if d['cbm_aligned'] is not None]

        def fit(x, y):
            if len(x) < 2: return 0.0, 0.0
            coeffs = np.polyfit(x, y, 1)
            p = np.poly1d(coeffs)
            y_hat = p(x)
            y_bar = np.mean(y)
            r2 = 1 - (np.sum((y - y_hat)**2) / np.sum((y - y_bar)**2))
            return coeffs[0], r2

        h_dp, h_r2 = fit(strains, v_aligned)
        e_dp, e_r2 = fit(strains, c_aligned)

        with open(output_file, 'w') as f:
            f.write(f"electron {e_dp:.4f} {e_r2:.4f} hole {h_dp:.4f} {h_r2:.4f}\n")
            f.write("Strain\tVBM(eV)\tCBM(eV)\tVacuum(eV)\tVBM_Aligned\tCBM_Aligned\n")
            for d in data:
                f.write(f"{d['strain']:+.4f}\t{d['vbm']}\t{d['cbm']}\t{d['vacuum']}\t"
                        f"{d['vbm_aligned'] if d['vbm_aligned'] else 'NaN'}\t"
                        f"{d['cbm_aligned'] if d['cbm_aligned'] else 'NaN'}\n")

def run():
    DeformationExtract225().run()