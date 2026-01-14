from plugin_base import PluginBase, input_path
import shutil
from pathlib import Path

class GeneratePoscarFolders311(PluginBase):
    name = "Generate POSCAR Folders"
    category = "High-throughput Calculation"

    def run(self):
        print("=== Step 1: Generate POSCAR Folders ===")
        src_dir = input_path("Enter source directory (containing .vasp files): ").strip()
        dst_dir = input_path("Enter destination parent directory: ").strip()

        src_path = Path(src_dir)
        dst_path = Path(dst_dir)
        
        if not src_path.exists():
            print(f"[Error] Source directory {src_dir} not found.")
            return

        dst_path.mkdir(parents=True, exist_ok=True)

        vasp_files = sorted(src_path.glob("*.vasp"))
        if not vasp_files:
            print("[-] No .vasp files found.")
            return

        count = 0
        for vasp_file in vasp_files:
            # 创建以编号命名的文件夹
            prefix = vasp_file.stem
            workdir = dst_path / prefix
            workdir.mkdir(parents=True, exist_ok=True)

            # 复制并重命名为 POSCAR
            shutil.copy(vasp_file, workdir / "POSCAR")
            count += 1
            print(f"  [+] Created folder and POSCAR: {prefix}")

        print(f"\n[Success] Processed {count} structures.")
        input("Press Enter to return...")

def run():
    plugin = GeneratePoscarFolders311()
    plugin.run()