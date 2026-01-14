from plugin_base import PluginBase, input_path, input_text
from pathlib import Path
import shutil

class PFScreen412(PluginBase):
    name = "PF/t Screening"
    category = "High-throughput Screen"

    def run(self):
        try:
            # 获取源父目录（包含要筛选的子目录）
            src_dir = input_path("Enter source parent directory (contains subdirectories to screen): ").strip()
            src_path = Path(src_dir)
            if not src_path.exists():
                print(f"[Error] Source directory {src_dir} does not exist.")
                input("Press Enter to continue...")
                return

            # 获取目标目录
            dst_dir = input_path("Enter target directory to save screened subdirectories: ").strip()
            dst_path = Path(dst_dir)
            dst_path.mkdir(parents=True, exist_ok=True)

            # 获取筛选文件路径（在当前工作目录的result/pf_data_processing中）
            pf_file_input = input_path("Enter path to peak info file (e.g., result/pf_data_processing/filtered_by_first_peak_negative_n1e+11_to_1e+15_pf1e+15_peak_info.txt): ").strip()
            peak_file = Path(pf_file_input)
            
            if not peak_file.exists():
                print(f"[Error] Peak info file not found at: {peak_file}")
                input("Press Enter to continue...")
                return

            print(f"Using peak info file: {peak_file}")

            # 读取peak信息文件并提取SampleID
            selected_ids = self.read_peak_info_file(peak_file)
            if not selected_ids:
                print("[Info] No valid SampleIDs found in the peak info file.")
                input("Press Enter to continue...")
                return

            print(f"Found {len(selected_ids)} SampleIDs to screen")
            
            # 显示前几个SampleID作为预览
            if len(selected_ids) > 0:
                preview_ids = selected_ids[:5] if len(selected_ids) > 5 else selected_ids
                print(f"SampleIDs preview: {', '.join(preview_ids)}" + ("..." if len(selected_ids) > 5 else ""))
            
            # 确认是否继续
            confirm = input_text(f"Continue to copy {len(selected_ids)} directories? (y/n): ").strip().lower()
            if confirm != 'y':
                print("Operation cancelled.")
                input("Press Enter to continue...")
                return

            # 复制筛选的子目录
            copied = self.copy_selected_directories(src_path, dst_path, selected_ids)

            if not copied:
                print("No directories were copied.")
                input("Press Enter to continue...")
                return

            # 保存结果报告，传递src_path参数
            self.save_results(src_path, dst_path, selected_ids, copied, peak_file.name)

            print(f"\n[Done] {len(copied)} subdirectories copied to {dst_path}")
            
        except Exception as e:
            print(f"[Unexpected Error] {e}")
            import traceback
            traceback.print_exc()
        
        input("Press Enter to continue...")

    def read_peak_info_file(self, peak_file):
        """
        读取peak信息文件，提取SampleID列表
        """
        selected_ids = []
        try:
            with open(peak_file, 'r') as f:
                lines = f.readlines()
            
            header_found = False
            for line in lines:
                line = line.strip()
                # 跳过注释行和空行
                if not line or line.startswith('#'):
                    continue
                
                parts = line.split('\t')
                if len(parts) >= 1:
                    sample_id = parts[0].strip()
                    
                    # 检查是否是表头
                    if sample_id.lower() in ['sampleid', 'id']:
                        header_found = True
                        continue
                    
                    # 确保是有效的ID（数字格式）
                    if sample_id and sample_id.isdigit() and sample_id not in selected_ids:
                        selected_ids.append(sample_id)
            
            print(f"Found {len(selected_ids)} SampleIDs in peak info file")
            return selected_ids
            
        except Exception as e:
            print(f"[Error] Failed to read peak info file {peak_file}: {e}")
            return []

    def copy_selected_directories(self, src_path, dst_path, selected_ids):
        """
        复制筛选的子目录到目标目录
        """
        copied = []
        not_found_ids = []
        
        for sample_id in selected_ids:
            # 查找匹配的子目录
            dir_matches = []
            for item in src_path.iterdir():
                if item.is_dir():
                    # 检查目录名是否以 sample_id 开头（支持 sample_id_xxx 格式）
                    if item.name.startswith(f"{sample_id}_") or item.name == sample_id:
                        dir_matches.append(item)
            
            if not dir_matches:
                not_found_ids.append(sample_id)
                continue
            
            # 复制所有匹配的目录
            for match in dir_matches:
                try:
                    dst_sub = dst_path / match.name
                    if dst_sub.exists():
                        shutil.rmtree(dst_sub)
                    shutil.copytree(match, dst_sub)
                    copied.append((sample_id, match.name))
                    print(f"✓ Copied: {match.name}")
                except Exception as e:
                    print(f"[Error] Failed to copy {match.name}: {e}")
        
        # 显示未找到的ID
        if not_found_ids:
            preview_not_found = not_found_ids[:5] if len(not_found_ids) > 5 else not_found_ids
            print(f"[Warning] {len(not_found_ids)} SampleIDs not found in source directory: {', '.join(preview_not_found)}" + 
                  ("..." if len(not_found_ids) > 5 else ""))
        
        return copied

    def save_results(self, src_path, dst_path, selected_ids, copied, peak_file_name):
        """
        保存筛选结果报告
        """
        result_dir = Path("result")
        result_dir.mkdir(exist_ok=True)
        
        # 保存筛选的ID列表
        ids_file = result_dir / "pf_screened_ids.txt"
        with open(ids_file, "w") as f:
            f.write("SampleID\n")
            for sample_id in selected_ids:
                f.write(f"{sample_id}\n")
        
        # 保存详细报告
        report = dst_path / "pf_screening_report.txt"
        with open(report, "w") as f:
            f.write("PF/t Screening Report\n")
            f.write("=" * 50 + "\n")
            f.write(f"Source peak info file: {peak_file_name}\n")
            f.write(f"Source directory: {src_path}\n")
            f.write(f"Target directory: {dst_path}\n")
            f.write(f"Selected {len(selected_ids)} SampleIDs\n")
            f.write(f"Successfully copied {len(copied)} subdirectories\n\n")
            f.write("SampleID\tDirectoryName\n")
            f.write("-" * 30 + "\n")
            for sample_id, dir_name in copied:
                f.write(f"{sample_id}\t{dir_name}\n")
        
        print(f"Screened IDs saved to: {ids_file}")
        print(f"Detailed report saved to: {report}")