from plugin_base import PluginBase, input_path, input_text
import os
from pathlib import Path

class DeformationPotentialPrep329(PluginBase):
    name = "Deformation Potential E1 Prep"
    category = "High-throughput Calculation"

    def run(self):
        print("=== Deformation Potential E1 Prep (Plugin 329) ===")

        # 1. 获取输入输出路径
        src_dir = input_path("Enter source directory (containing .vasp files): ").strip()
        src_path = Path(src_dir)
        if not src_path.exists():
            print(f"[Error] Directory {src_dir} does not exist.")
            return

        target_dir = input_path("Enter target output directory: ").strip()
        target_path = Path(target_dir)
        
        # 2. 读取当前目录下的 INPUT-E.in
        input_e_file = Path("INPUT-E.in")
        if not input_e_file.exists():
            print(f"[Error] INPUT-E.in not found in current directory.")
            return

        try:
            with open(input_e_file, 'r') as f:
                lines = f.readlines()
                # 第一行：应变点数量
                # 第二行：应变值列表
                strains = [float(x) for x in lines[1].split()]
        except Exception as e:
            print(f"[Error] Failed to parse INPUT-E.in: {e}")
            return

        # 3. 处理文件
        self.process_structures(src_path, target_path, strains)
        print(f"\n=== Processing completed. Results in: {target_dir} ===")

    def process_structures(self, src_path, target_path, strains):
        vasp_files = list(src_path.glob("*.vasp"))
        if not vasp_files:
            print("[Warning] No .vasp files found.")
            return

        for vfile in vasp_files:
            struct_id = vfile.stem  # 获取编号如 0028
            print(f"Processing: {struct_id}")

            # 读取原始 POSCAR 内容
            with open(vfile, 'r') as f:
                lines = f.readlines()

            for s in strains:
                # 格式化应变字符串，如 +0.003, -0.010
                s_str = f"{s:+.3f}"
                
                # 逻辑判断：0.000 不区分 X, Y
                if abs(s) < 1e-9:
                    sub_dir = target_path / struct_id
                    self.save_strained_poscar(lines, sub_dir, 0.0, None)
                else:
                    # X 方向
                    sub_dir_x = target_path / f"{struct_id}_X_{s_str}"
                    self.save_strained_poscar(lines, sub_dir_x, s, 'X')
                    
                    # Y 方向
                    sub_dir_y = target_path / f"{struct_id}_Y_{s_str}"
                    self.save_strained_poscar(lines, sub_dir_y, s, 'Y')

    def save_strained_poscar(self, original_lines, output_dir, strain, direction):
        """
        应用应变并保存为 POSCAR
        """
        os.makedirs(output_dir, exist_ok=True)
        
        # 解析晶格矢量 (3-5行)
        lattice = [
            list(map(float, original_lines[2].split())),
            list(map(float, original_lines[3].split())),
            list(map(float, original_lines[4].split()))
        ]

        # 应用应变到晶格矢量 (分数坐标不变)
        if direction == 'X':
            lattice[0] = [val * (1 + strain) for val in lattice[0]]
        elif direction == 'Y':
            lattice[1] = [val * (1 + strain) for val in lattice[1]]

        # 写入文件
        with open(output_dir / "POSCAR", 'w') as f:
            f.write(original_lines[0]) # 抬头
            f.write(original_lines[1]) # 缩放因子
            for vec in lattice:
                f.write(f"  {vec[0]:18.14f}  {vec[1]:18.14f}  {vec[2]:18.14f}\n")
            f.writelines(original_lines[5:]) # 其余部分（元素名、数量、坐标模式、原子坐标）

def run():
    plugin = DeformationPotentialPrep329()
    plugin.run()