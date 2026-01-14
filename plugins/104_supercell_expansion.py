from plugin_base import PluginBase, input_path, input_text
import os
import numpy as np
from pathlib import Path

class SupercellExpander104(PluginBase):
    name = "Supercell Expansion"
    category = "Structure Processing"

    def calculate_vector_lengths(self, lines):
        """计算晶格向量的长度"""
        lengths = []
        for i in range(3):
            vector = [float(x) for x in lines[2+i].split()]
            length = np.linalg.norm(vector)
            lengths.append(length)
        return lengths

    def get_expansion_for_file(self, vasp_file, dimension, threshold):
        """为单个文件计算所需的扩胞倍数"""
        try:
            with open(vasp_file, 'r') as f:
                lines = f.readlines()
            
            vector_lengths = self.calculate_vector_lengths(lines)
            
            if dimension == '2':
                # 对于2D材料，只考虑前两个向量
                min_length = min(vector_lengths[0], vector_lengths[1])
            else:  # 3D
                min_length = min(vector_lengths)
            
            # 计算需要的扩胞倍数
            expansion_factor = max(1, int(np.ceil(threshold / min_length)))
            
            if dimension == '2':
                expansion_dims = [expansion_factor, expansion_factor, 1]
            else:  # 3D
                expansion_dims = [expansion_factor, expansion_factor, expansion_factor]
            
            print(f"  {vasp_file.name}: min lattice length = {min_length:.3f} Å")
            print(f"    -> Expansion needed: {expansion_dims[0]}x{expansion_dims[1]}x{expansion_dims[2]}")
            
            return expansion_dims, min_length
            
        except Exception as e:
            print(f"  Error analyzing {vasp_file.name}: {e}")
            # 对于无法分析的文件，使用保守的扩胞
            if dimension == '2':
                return [2, 2, 1], threshold
            else:
                return [2, 2, 2], threshold

    def expand_supercell_direct(self, input_file, output_file, dim):
        """直接扩胞的正确实现"""
        try:
            with open(input_file, 'r') as f:
                lines = f.readlines()
            
            comment = lines[0].strip()
            scale_factor = float(lines[1].strip())
            
            # 读取晶格
            lattice = []
            for i in range(3):
                lattice.append([float(x) for x in lines[2+i].split()])
            
            # 扩胞晶格
            supercell_lattice = []
            for i in range(3):
                supercell_lattice.append([x * dim[i] for x in lattice[i]])
            
            # 读取原子信息
            elements = lines[5].split()
            num_each_type = [int(x) for x in lines[6].split()]
            total_atoms = sum(num_each_type)
            coord_type = lines[7].strip().upper()
            
            # 读取原子坐标
            positions = []
            for i in range(8, 8 + total_atoms):
                pos = [float(x) for x in lines[i].split()[:3]]
                positions.append(pos)
            
            # 生成超胞原子坐标
            supercell_positions = []
            supercell_elements = []
            
            # 创建元素列表
            element_list = []
            for elem, count in zip(elements, num_each_type):
                element_list.extend([elem] * count)
            
            # 为每个原子生成重复
            for atom_idx, (elem, pos) in enumerate(zip(element_list, positions)):
                for i in range(dim[0]):
                    for j in range(dim[1]):
                        for k in range(dim[2]):
                            new_pos = [
                                (pos[0] + i) / dim[0],
                                (pos[1] + j) / dim[1],
                                (pos[2] + k) / dim[2]
                            ]
                            
                            # 规范化坐标到 [0, 1)
                            for idx in range(3):
                                if new_pos[idx] >= 1.0:
                                    new_pos[idx] -= 1.0
                                elif new_pos[idx] < 0.0:
                                    new_pos[idx] += 1.0
                            
                            supercell_positions.append(new_pos)
                            supercell_elements.append(elem)
            
            # 统计新元素数量
            new_num_each_type = []
            for elem in elements:
                new_num_each_type.append(supercell_elements.count(elem))
            
            # 写入文件
            with open(output_file, 'w') as f:
                f.write(f"{comment} - Supercell {dim[0]}x{dim[1]}x{dim[2]}\n")
                f.write(f"  {scale_factor:.16f}\n")
                
                for vec in supercell_lattice:
                    f.write("  {:18.16f} {:18.16f} {:18.16f}\n".format(*vec))
                
                f.write("  " + "   ".join(elements) + "\n")
                f.write("  " + "   ".join(str(x) for x in new_num_each_type) + "\n")
                f.write(f"{coord_type}\n")
                
                for pos in supercell_positions:
                    f.write("  {:18.16f} {:18.16f} {:18.16f}\n".format(*pos))
            
            return True
            
        except Exception as e:
            print(f"Error in direct expansion: {e}")
            import traceback
            traceback.print_exc()
            return False

    def run(self):
        print("=== Supercell Expansion Tool (Individual File Expansion) ===\n")
        
        # 获取输入参数
        src_dir = input_path("Enter source directory: ").strip()
        dest_dir = input_path("Enter destination directory: ").strip()
        
        # 创建目标目录
        dest_path = Path(dest_dir)
        dest_path.mkdir(parents=True, exist_ok=True)
        
        # 选择扩胞模式
        print("\nSelect expansion mode:")
        print("1. Direct expansion (same expansion for all files)")
        print("2. Automatic threshold-based expansion (individual expansion per file)")
        
        mode_choice = input_text("Enter mode (1 or 2): ").strip()
        
        if mode_choice == "1":
            # 模式1：所有文件使用相同的扩胞倍数
            expansion_input = input_text("Enter expansion factors (e.g., 2 2 2 or 3 3 3): ").strip()
            try:
                expansion_dims = [int(x) for x in expansion_input.split()]
                if len(expansion_dims) != 3:
                    print("Error: Please enter exactly 3 numbers for expansion")
                    return
                print(f"\nUsing fixed expansion: {expansion_dims[0]}x{expansion_dims[1]}x{expansion_dims[2]} for all files")
            except ValueError:
                print("Error: Please enter valid integers")
                return
                
        elif mode_choice == "2":
            # 模式2：每个文件单独计算扩胞倍数
            dimension = input_text("Is this 2D or 3D material? (2/3): ").strip()
            if dimension not in ['2', '3']:
                print("Error: Please enter 2 or 3")
                return
                
            try:
                threshold = float(input_text("Enter threshold value (Å): ").strip())
                print(f"\nThreshold: {threshold} Å, Dimension: {dimension}D")
            except ValueError:
                print("Error: Please enter a valid number")
                return
            
            # 不在这里计算扩胞倍数，后面为每个文件单独计算
            expansion_dims = None
                
        else:
            print("Invalid mode selection")
            return
        
        # 处理所有VASP文件
        src_path = Path(src_dir)
        vasp_files = list(src_path.glob("*.vasp"))
        
        if not vasp_files:
            print("No VASP files found in source directory")
            return
        
        print(f"\nProcessing {len(vasp_files)} VASP files...")
        processed_count = 0
        
        for vasp_file in vasp_files:
            try:
                output_file = dest_path / vasp_file.name
                
                print(f"\nProcessing: {vasp_file.name}")
                
                # 根据模式选择扩胞倍数
                if mode_choice == "1":
                    # 模式1：使用固定的扩胞倍数
                    file_expansion_dims = expansion_dims
                    min_length = None  # 在模式1中不需要最小长度
                else:
                    # 模式2：为每个文件单独计算扩胞倍数
                    file_expansion_dims, min_length = self.get_expansion_for_file(
                        vasp_file, dimension, threshold
                    )
                
                # 执行扩胞
                success = self.expand_supercell_direct(vasp_file, output_file, file_expansion_dims)
                
                if success:
                    if mode_choice == "1":
                        print(f"  -> Expanded to {file_expansion_dims[0]}x{file_expansion_dims[1]}x{file_expansion_dims[2]}")
                    else:
                        print(f"  -> Expanded from {min_length:.3f} Å to {min_length * file_expansion_dims[0]:.3f} Å")
                    processed_count += 1
                else:
                    print(f"  -> Failed to expand {vasp_file.name}")
                    
            except Exception as e:
                print(f"Error processing {vasp_file.name}: {e}")
                import traceback
                traceback.print_exc()
        
        print(f"\nExpansion completed! Processed {processed_count} files.")
        print(f"Output directory: {dest_dir}")

# 测试函数
def test_individual_expansion():
    """测试单个文件扩胞功能"""
    expander = SupercellExpander104()
    
    # 创建不同晶格大小的测试文件
    test_files = [
        ("small.vasp", 2.0),  # 小晶格
        ("medium.vasp", 5.0), # 中等晶格  
        ("large.vasp", 8.0)   # 大晶格
    ]
    
    threshold = 10.0  # 阈值10Å
    
    for filename, lattice_size in test_files:
        test_content = f"""Test Structure {lattice_size}Å
1.0
{lattice_size} 0.0 0.0
0.0 {lattice_size} 0.0
0.0 0.0 {lattice_size}
Si
1
Direct
0.0 0.0 0.0"""
        
        with open(filename, 'w') as f:
            f.write(test_content)
        
        # 测试单个文件扩胞计算
        expansion_dims, min_length = expander.get_expansion_for_file(
            filename, '3', threshold
        )
        
        print(f"{filename}: lattice={lattice_size}Å, expansion={expansion_dims}")
        
        # 清理
        if os.path.exists(filename):
            os.remove(filename)

if __name__ == "__main__":
    test_individual_expansion()