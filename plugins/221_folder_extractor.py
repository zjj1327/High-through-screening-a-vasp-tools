from plugin_base import PluginBase, input_path, input_text
from pathlib import Path
import shutil
import os

class FolderExtractor221(PluginBase):
    name = "Extract Matched Folders"
    category = "File Extraction"

    def parse_sample_ids(self, file_path):
        """解析包含 SampleID 的文件，提取第一列 ID"""
        ids = set()
        try:
            with open(file_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    # 跳过注释行和空行
                    if not line or line.startswith('#'):
                        continue
                    # 跳过表头行
                    if "SampleID" in line:
                        continue
                    
                    # 提取第一列 (通常是 SampleID)
                    parts = line.split()
                    if parts:
                        ids.add(parts[0])
            return ids
        except Exception as e:
            print(f"Error reading ID file: {e}")
            return set()

    def run(self):
        print("=== Extract Matched Folders by ID (Code 221) ===\n")
        
        # 1. 输入参数
        id_file_rel = input_path("Enter path to SampleID file (relative to current): ").strip()
        src_dir = input_path("Enter source directory (where folders are): ").strip()
        dst_dir = input_path("Enter destination directory: ").strip()
        
        id_file_path = Path(id_file_rel).resolve()
        src_path = Path(src_dir)
        dst_path = Path(dst_dir)
        
        if not id_file_path.exists():
            print(f"Error: ID file not found at {id_file_path}")
            return
            
        # 2. 获取 ID 列表
        target_ids = self.parse_sample_ids(id_file_path)
        if not target_ids:
            print("No valid SampleIDs found in the file.")
            return
        
        print(f"Loaded {len(target_ids)} unique IDs to filter.")
        dst_path.mkdir(parents=True, exist_ok=True)
        
        # 3. 遍历源目录并匹配
        processed = 0
        missing_ids = target_ids.copy()
        
        print("\nStarting copying process...")
        for subdir in src_path.iterdir():
            if subdir.is_dir():
                # 假设文件夹命名方式为 "0028_xxxx" 或直接是 "0028"
                prefix = subdir.name.split("_")[0]
                
                if prefix in target_ids:
                    target_dst = dst_path / subdir.name
                    try:
                        # 如果目标已存在则删除，防止报错（可选）
                        if target_dst.exists():
                            shutil.rmtree(target_dst)
                        
                        shutil.copytree(subdir, target_dst)
                        print(f"  [OK] Copied: {subdir.name}")
                        processed += 1
                        if prefix in missing_ids:
                            missing_ids.remove(prefix)
                    except Exception as e:
                        print(f"  [Error] Failed to copy {subdir.name}: {e}")

        # 4. 总结
        print(f"\nExtraction Finished!")
        print(f"Successfully copied: {processed} folders")
        if missing_ids:
            print(f"Note: {len(missing_ids)} IDs were not found in the source directory.")
            # 打印前5个缺失的作为参考
            print(f"Samples not found: {list(missing_ids)[:5]}...")