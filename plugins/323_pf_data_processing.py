from plugin_base import PluginBase, input_path, input_text
from pathlib import Path
import os
import sys
import glob
import numpy as np
import subprocess
import shutil
import re
from scipy.signal import find_peaks

def parse_scientific_notation(value_str):
    """解析科学计数法字符串为浮点数"""
    # 移除空格
    value_str = value_str.strip().replace(" ", "")
    
    # 匹配科学计数法模式：数字可选后跟e/E和指数
    pattern = r'^([-+]?\d*\.?\d+)(?:[eE]([-+]?\d+))?$'
    match = re.match(pattern, value_str)
    
    if match:
        base = float(match.group(1))
        exponent = int(match.group(2)) if match.group(2) else 0
        return base * (10 ** exponent)
    else:
        raise ValueError(f"Invalid scientific notation: {value_str}")

def parse_poscar(poscar_path):
    """解析POSCAR文件获取晶格参数"""
    with open(poscar_path, 'r') as f:
        lines = f.readlines()
    
    # 跳过前两行
    scale_factor = float(lines[1].strip())
    a_vector = list(map(float, lines[2].split()[:3]))
    b_vector = list(map(float, lines[3].split()[:3]))
    
    # 计算面积 (a × b 的模长)
    cross_product = np.cross(a_vector, b_vector)
    area = np.linalg.norm(cross_product) * scale_factor**2
    
    return area * 1e-16  # 转换为平方米

def process_trace_file(trace_file, poscar_path, output_dir):
    """处理单个.trace文件，分成正负两份"""
    # 读取POSCAR文件计算面积
    area = parse_poscar(poscar_path)
    
    # 读取.trace文件数据
    data = np.loadtxt(trace_file, skiprows=1)
    
    # 按温度分类
    unique_temps = np.unique(data[:, 1])
    
    # 处理正N值和负N值的数据
    positive_data = []
    negative_data = []
    
    for temp in unique_temps:
        temp_mask = data[:, 1] == temp
        temp_data = data[temp_mask]
        
        # 计算新的第二列：N / area
        n_values = temp_data[:, 2] / area
        
        # 计算新列：PF/t = S^2 * sigma/tau0 * 1e4
        pf_t_values = (temp_data[:, 4] ** 2) * temp_data[:, 5] * 1e4
        
        # 分离正负N值
        positive_mask = n_values >= 0
        negative_mask = n_values < 0
        
        if np.any(positive_mask):
            positive_n = n_values[positive_mask]
            positive_pf = pf_t_values[positive_mask]
            # 移除温度列，只保留N值和PF/t值
            positive_processed = np.column_stack((positive_n, positive_pf))
            positive_data.append(positive_processed)
        
        if np.any(negative_mask):
            negative_n = np.abs(n_values[negative_mask])  # 负N值取绝对值
            negative_pf = pf_t_values[negative_mask]
            # 移除温度列，只保留N值和PF/t值
            negative_processed = np.column_stack((negative_n, negative_pf))
            negative_data.append(negative_processed)
    
    # 创建基础文件名
    base_name = os.path.basename(trace_file).replace('.trace', '')
    output_files = []
    
    # 提取样本ID（第一个下划线之前的部分）
    sample_id = base_name.split('_')[0]
    
    # 保存正N值数据
    if positive_data:
        positive_final = np.vstack(positive_data)
        positive_file = os.path.join(output_dir, f"{base_name}_p.dat")
        header = f"ID\t|N|[e/m**2]\t{sample_id}"
        # 为每一行添加样本ID
        with open(positive_file, 'w') as f:
            f.write(header + '\n')
            for row in positive_final:
                f.write(f"{sample_id}\t{row[0]:.6e}\t{row[1]:.6e}\n")
        output_files.append(positive_file)
    
    # 保存负N值数据（N值已取绝对值）
    if negative_data:
        negative_final = np.vstack(negative_data)
        negative_file = os.path.join(output_dir, f"{base_name}_n.dat")
        header = f"ID\t|N|[e/m**2]\t{sample_id}"
        # 为每一行添加样本ID
        with open(negative_file, 'w') as f:
            f.write(header + '\n')
            for row in negative_final:
                f.write(f"{sample_id}\t{row[0]:.6e}\t{row[1]:.6e}\n")
        output_files.append(negative_file)
    
    return output_files, sample_id, positive_final if positive_data else None, negative_final if negative_data else None

def find_first_peak_in_n_range(data, n_min=1e11, n_max=1e15, prominence_ratio=0.1):
    """
    在指定n范围内找到第一个峰
    返回第一个峰的峰值和位置
    """
    if data is None or len(data) == 0:
        return None, None, None
    
    # 筛选n范围内的数据
    n_mask = (data[:, 0] >= n_min) & (data[:, 0] <= n_max)
    n_range_data = data[n_mask]
    
    if len(n_range_data) < 3:  # 至少需要3个点才能检测峰
        return None, None, None
    
    # 提取n值和PF/t值
    n_values = n_range_data[:, 0]
    pf_values = n_range_data[:, 1]
    
    # 计算 prominence（突出度）阈值
    pf_range = np.max(pf_values) - np.min(pf_values)
    prominence = pf_range * prominence_ratio
    
    try:
        # 使用scipy的find_peaks找到所有峰
        peaks, properties = find_peaks(pf_values, prominence=prominence)
        
        if len(peaks) > 0:
            # 找到第一个峰（n值最小的峰）
            first_peak_index = peaks[0]
            first_peak_n = n_values[first_peak_index]
            first_peak_pf = pf_values[first_peak_index]
            
            return first_peak_pf, first_peak_n, first_peak_index
        else:
            return None, None, None
            
    except Exception as e:
        print(f"Peak detection error: {e}")
        return None, None, None

def extract_sample_prefix(filename):
    """从文件名中提取前缀（第一个下划线之前的部分）"""
    # 移除_n.dat或_p.dat后缀
    clean_name = filename.replace('_n.dat', '').replace('_p.dat', '')
    if '_' in clean_name:
        return clean_name.split('_')[0]
    else:
        return clean_name.split('.')[0]

def create_horizontal_combined_file(all_sample_data, output_file, data_type):
    """创建横向排列的总数据文件"""
    # 找到所有样本中数据点最多的数量
    max_data_points = max(len(data) for data in all_sample_data.values())
    
    with open(output_file, 'w') as f:
        # 写入表头
        header = ""
        for sample_id in all_sample_data.keys():
            header += f"{sample_id}\t|N|[e/m**2]\t{sample_id}\t"
        f.write(header.rstrip('\t') + '\n')
        
        # 写入数据
        for i in range(max_data_points):
            line = ""
            for sample_id, data in all_sample_data.items():
                if i < len(data):
                    n_value = data[i][0]
                    pf_value = data[i][1]
                    line += f"{sample_id}\t{n_value:.6e}\t{pf_value:.6e}\t"
                else:
                    line += "\t\t\t"  # 空数据用制表符填充
            f.write(line.rstrip('\t') + '\n')
    
    print(f"Horizontal {data_type} data saved to: {output_file}")

def filter_samples_by_first_peak(all_sample_data, n_min, n_max, pf_threshold, data_type, prominence_ratio=0.1):
    """
    筛选在n范围内第一个峰的峰值大于等于阈值的样本
    返回筛选后的样本数据（完整数据）
    """
    filtered_data = {}
    peak_info = {}  # 保存峰的详细信息
    
    for sample_id, data in all_sample_data.items():
        if data is None:
            continue
            
        first_peak_pf, first_peak_n, peak_index = find_first_peak_in_n_range(data, n_min, n_max, prominence_ratio)
        
        if first_peak_pf is not None and first_peak_pf >= pf_threshold:
            filtered_data[sample_id] = data  # 保留完整数据
            peak_info[sample_id] = {
                'peak_pf': first_peak_pf,
                'peak_n': first_peak_n,
                'peak_index': peak_index
            }
            print(f"Sample {sample_id}: first peak PF/t = {first_peak_pf:.2e} at n = {first_peak_n:.2e} >= {pf_threshold:.2e} -> INCLUDED")
        elif first_peak_pf is not None:
            print(f"Sample {sample_id}: first peak PF/t = {first_peak_pf:.2e} at n = {first_peak_n:.2e} < {pf_threshold:.2e} -> EXCLUDED")
        else:
            print(f"Sample {sample_id}: no peak found in n-range -> EXCLUDED")
    
    return filtered_data, peak_info

def create_filtered_horizontal_file(all_sample_data, output_file, data_type, n_min, n_max, pf_threshold, peak_info):
    """创建筛选后的横向排列数据文件"""
    if not all_sample_data:
        print(f"No {data_type} samples meet the filtering criteria")
        return False
    
    # 创建横向文件
    create_horizontal_combined_file(all_sample_data, output_file, f"filtered {data_type}")
    
    # 创建峰信息文件
    peak_info_file = output_file.replace('.dat', '_peak_info.txt')
    with open(peak_info_file, 'w') as f:
        f.write(f"# First Peak Information - {data_type}\n")
        f.write(f"# Filter criteria: first peak PF/t in n-range [{n_min:.1e}, {n_max:.1e}] >= {pf_threshold:.2e}\n")
        f.write("SampleID\tPeak_PF/t\tPeak_|N|[e/m**2]\n")
        for sample_id, info in peak_info.items():
            f.write(f"{sample_id}\t{info['peak_pf']:.6e}\t{info['peak_n']:.6e}\n")
    
    print(f"Filtered horizontal {data_type} data saved to: {output_file}")
    print(f"Peak information saved to: {peak_info_file}")
    print(f"Filter criteria: first peak PF/t in n-range [{n_min:.1e}, {n_max:.1e}] >= {pf_threshold:.2e}")
    print(f"Total {data_type} samples included: {len(all_sample_data)}")
    return True

def process_pf_data(parent_dir, n_min=1e11, n_max=1e15, pf_threshold=0, prominence_ratio=0.1):
    """处理PF数据的主函数"""
    # 创建输出目录 - 保存在当前目录的result文件夹中
    current_dir = Path.cwd()
    result_dir = current_dir / "result" / "pf_data_processing"
    result_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Processing data from: {parent_dir}")
    print(f"Results will be saved to: {result_dir}")
    print(f"Filter criteria: first peak PF/t in n-range [{n_min:.1e}, {n_max:.1e}] >= {pf_threshold:.2e}")
    print(f"Peak detection prominence ratio: {prominence_ratio}")
    
    # 查找所有子目录中的.trace文件
    trace_files = []
    for root, dirs, files in os.walk(parent_dir):
        for file in files:
            if file.endswith('.trace'):
                trace_files.append(os.path.join(root, file))
    
    print(f"Found {len(trace_files)} trace files")
    
    # 处理每个.trace文件，分成正负两份
    all_positive_data = {}  # {sample_id: data_array}
    all_negative_data = {}  # {sample_id: data_array}
    
    for trace_file in trace_files:
        trace_dir = os.path.dirname(trace_file)
        poscar_path = os.path.join(trace_dir, 'POSCAR')
        
        if os.path.exists(poscar_path):
            try:
                generated_files, sample_id, positive_data, negative_data = process_trace_file(trace_file, poscar_path, result_dir)
                print(f"Processed: {trace_file} -> {len(generated_files)} files")
                
                # 存储完整数据用于横向合并
                if positive_data is not None:
                    all_positive_data[sample_id] = positive_data
                
                if negative_data is not None:
                    all_negative_data[sample_id] = negative_data
                
            except Exception as e:
                print(f"Error processing {trace_file}: {e}")
        else:
            print(f"POSCAR not found in {trace_dir}")
    
    print(f"Processed {len(all_positive_data)} positive samples and {len(all_negative_data)} negative samples")
    
    # 创建原始横向排列的总文件
    if all_positive_data:
        horizontal_positive_file = result_dir / 'horizontal_combined_positive.dat'
        create_horizontal_combined_file(all_positive_data, str(horizontal_positive_file), "positive")
    
    if all_negative_data:
        horizontal_negative_file = result_dir / 'horizontal_combined_negative.dat'
        create_horizontal_combined_file(all_negative_data, str(horizontal_negative_file), "negative")
    
    # 创建基于第一个峰筛选的横向排列文件
    if all_positive_data:
        filtered_positive_file = result_dir / f'filtered_by_first_peak_positive_n{n_min:.0e}_to_{n_max:.0e}_pf{pf_threshold:.0e}.dat'
        filtered_positive_data, positive_peak_info = filter_samples_by_first_peak(
            all_positive_data, n_min, n_max, pf_threshold, "positive", prominence_ratio
        )
        success = create_filtered_horizontal_file(
            filtered_positive_data, str(filtered_positive_file), "positive", 
            n_min, n_max, pf_threshold, positive_peak_info
        )
        if success:
            print(f"Filtered positive data by first peak saved to: {filtered_positive_file}")
    
    if all_negative_data:
        filtered_negative_file = result_dir / f'filtered_by_first_peak_negative_n{n_min:.0e}_to_{n_max:.0e}_pf{pf_threshold:.0e}.dat'
        filtered_negative_data, negative_peak_info = filter_samples_by_first_peak(
            all_negative_data, n_min, n_max, pf_threshold, "negative", prominence_ratio
        )
        success = create_filtered_horizontal_file(
            filtered_negative_data, str(filtered_negative_file), "negative", 
            n_min, n_max, pf_threshold, negative_peak_info
        )
        if success:
            print(f"Filtered negative data by first peak saved to: {filtered_negative_file}")
    
    return result_dir

class PFDataProcessing323(PluginBase):
    name = "PF Data Processing"
    category = "High-throughput Calculation"

    def run(self):
        print("PF Data Processing")
        print("==================")
        print("This module processes .trace files from BoltzTraP2 calculations")
        print("and extracts power factor data for analysis.\n")
        
        # 获取输入参数
        parent_dir = input_path("Enter parent directory containing .trace files: ").strip()
        parent_path = Path(parent_dir)
        
        if not parent_path.exists():
            print(f"[Error] Directory {parent_dir} does not exist.")
            return
        
        # 获取筛选参数
        print("\n--- First Peak Detection Settings ---")
        print("Default n-range for peak detection: 1e11 to 1e15")
        n_min = 1e11
        n_max = 1e15
        
        print("\nEnter PF/t threshold value for first peak (supports scientific notation):")
        print("Examples: 1e15, 2.5e14, 1000, 0.5e16")
        pf_threshold_input = input_text("First peak PF/t threshold (default 0): ").strip()
        
        if pf_threshold_input == "":
            pf_threshold = 0
        else:
            try:
                pf_threshold = parse_scientific_notation(pf_threshold_input)
                print(f"Parsed threshold: {pf_threshold:.2e}")
            except ValueError as e:
                print(f"[Error] {e}. Using default threshold 0.")
                pf_threshold = 0
        
        # 获取峰检测参数
        print("\nEnter peak prominence ratio (0.0 to 1.0):")
        print("Higher values require more prominent peaks (default 0.1)")
        prominence_input = input_text("Peak prominence ratio: ").strip()
        
        if prominence_input == "":
            prominence_ratio = 0.1
        else:
            try:
                prominence_ratio = float(prominence_input)
                if prominence_ratio < 0 or prominence_ratio > 1:
                    print("Prominence ratio must be between 0.0 and 1.0. Using default 0.1.")
                    prominence_ratio = 0.1
            except ValueError:
                print("Invalid prominence ratio. Using default 0.1.")
                prominence_ratio = 0.1
        
        print(f"\nFilter criteria: first peak PF/t in n-range [{n_min:.1e}, {n_max:.1e}] >= {pf_threshold:.2e}")
        print(f"Peak detection prominence ratio: {prominence_ratio}")
        
        # 处理数据
        try:
            result_dir = process_pf_data(parent_dir, n_min, n_max, pf_threshold, prominence_ratio)
            print(f"\n[Success] PF data processing completed!")
            print(f"All results saved to: {result_dir}")
        except Exception as e:
            print(f"[Error] Processing failed: {e}")
            import traceback
            traceback.print_exc()
        
        input("\nPress Enter to continue...")

if __name__ == "__main__":
    plugin = PFDataProcessing323()
    plugin.run()