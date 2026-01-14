import os
import numpy as np
import re
from pathlib import Path
from plugin_base import PluginBase, input_path, input_text

class HexOrthogonalizer115(PluginBase):
    name = "Hex-to-Ortho Transformation"
    category = "Structure Processing"

    def parse_vasp(self, lines):
        """解析VASP POSCAR文件"""
        scale = float(lines[1].strip())
        lattice = np.array([list(map(float, lines[i].split())) for i in range(2, 5)])
        elements = lines[5].split()
        counts = list(map(int, lines[6].split()))
        
        mode = lines[7].strip()
        atom_start = 8
        if mode.lower().startswith('s'): # 处理 Selective dynamics
            mode = lines[8].strip()
            atom_start = 9
            
        total_atoms = sum(counts)
        coords = []
        for i in range(atom_start, atom_start + total_atoms):
            coords.append(list(map(float, lines[i].split()[:3])))
        
        atom_list = []
        for elem, count in zip(elements, counts):
            atom_list.extend([elem] * count)
            
        return {
            "scale": scale, "lattice": lattice, "elements": elements, 
            "counts": counts, "mode": mode, "coords": np.array(coords), 
            "atom_types": atom_list
        }

    def transform_to_ortho(self, data):
        """核心转换逻辑: a'=a, b'=a+2b, c'=c"""
        lat = data["lattice"]
        # 转换矩阵: 将原始基矢 a, b 转换为 a, a+2b
        trans_matrix = np.array([
            [1, 0, 0],
            [1, 2, 0],
            [0, 0, 1]
        ])
        
        new_lattice = np.dot(trans_matrix, lat)
        inv_new_lattice = np.linalg.inv(new_lattice)
        
        new_coords = []
        new_atom_types = []
        
        # 转换矩阵行列式为2，意味着体积翻倍，需搜索邻近格点补充原子
        for i in [0, 1]:
            for j in [0, 1]:
                shift = np.array([i, j, 0])
                for old_f, t in zip(data["coords"], data["atom_types"]):
                    # 笛卡尔坐标 R = f * Old_Lattice
                    cart = np.dot(old_f + shift, lat)
                    # 新分数坐标 f' = R * Inv_New_Lattice
                    new_f = np.dot(cart, inv_new_lattice)
                    
                    # 筛选落在新晶胞 [0, 1) 内的原子
                    if np.all(new_f >= -0.001) and np.all(new_f < 0.999):
                        new_coords.append(new_f)
                        new_atom_types.append(t)

        # 重新排序并计数
        final_coords = []
        new_counts = []
        for el in data["elements"]:
            count = 0
            for i in range(len(new_atom_types)):
                if new_atom_types[i] == el:
                    final_coords.append(new_coords[i])
                    count += 1
            new_counts.append(count)
            
        return {
            "lattice": new_lattice, "elements": data["elements"],
            "counts": new_counts, "coords": final_coords
        }

    def run(self):
        print("=== Hexagonal to Orthorhombic Tool (Code 114) ===\n")
        src_dir = input_path("Enter source directory: ").strip()
        dest_dir = input_path("Enter destination directory: ").strip()
        
        src_path = Path(src_dir)
        dest_path = Path(dest_dir)
        dest_path.mkdir(parents=True, exist_ok=True)
        
        vasp_files = list(src_path.glob("*.vasp"))
        if not vasp_files:
            print("No .vasp files found.")
            return

        print(f"Processing {len(vasp_files)} files...")
        
        for vf in vasp_files:
            try:
                # 提取文件名开头的编号 (如 0028_W1... -> 0028.vasp)
                match = re.match(r"(\d+)", vf.name)
                save_name = (match.group(1) + ".vasp") if match else vf.name
                
                with open(vf, 'r') as f:
                    lines = [line.strip() for line in f.readlines() if line.strip()]
                
                raw_data = self.parse_vasp(lines)
                result = self.transform_to_ortho(raw_data)
                
                with open(dest_path / save_name, 'w') as f:
                    f.write(f"Ortho_{save_name}\n")
                    f.write(f" {raw_data['scale']:.10f}\n")
                    for vec in result["lattice"]:
                        f.write(f"   {vec[0]:18.16f} {vec[1]:18.16f} {vec[2]:18.16f}\n")
                    f.write("  " + "  ".join(result["elements"]) + "\n")
                    f.write("  " + "  ".join(map(str, result["counts"])) + "\n")
                    f.write("Direct\n")
                    for c in result["coords"]:
                        f.write(f" {c[0]:18.16f} {c[1]:18.16f} {c[2]:18.16f}\n")
                
                print(f"  [OK] {vf.name} -> {save_name}")
            except Exception as e:
                print(f"  [ERROR] {vf.name}: {e}")

        print(f"\nTask Finished. Files saved in: {dest_dir}")