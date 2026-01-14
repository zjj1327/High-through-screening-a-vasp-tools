from plugin_base import PluginBase, input_path, input_text
from pathlib import Path
import shutil

class FileExtractor211(PluginBase):
    name = "Extract Specific Files"
    category = "File Extraction"

    def standardize_name(self, file_path: Path, prefix: str):
        try:
            with open(file_path, "r") as f:
                lines = f.readlines()
            if len(lines) < 7: return None
            elements = lines[5].split()
            counts = lines[6].split()
            base_name = "".join(f"{e}{c}" for e, c in zip(elements, counts))
            return f"{prefix}_{base_name}.vasp"
        except Exception:
            return None

    def run(self):
        print("=== Extract Files from Subdirectories (Code 211) ===\n")
        src_dir = input_path("Enter source directory: ").strip()
        dst_dir = input_path("Enter destination directory: ").strip()
        filename = input_text("Enter filename to extract (e.g. CONTCAR): ").strip()

        src_path = Path(src_dir)
        dst_path = Path(dst_dir)
        dst_path.mkdir(parents=True, exist_ok=True)

        processed = 0
        for subdir in src_path.iterdir():
            if subdir.is_dir():
                target_file = subdir / filename
                if target_file.exists():
                    prefix = subdir.name.split("_")[0]
                    if filename.upper() in ["CONTCAR", "POSCAR"]:
                        new_name = self.standardize_name(target_file, prefix)
                    else:
                        new_name = f"{subdir.name}_{filename}"
                    
                    if new_name:
                        shutil.copy(target_file, dst_path / new_name)
                        processed += 1
        print(f"\nFinished. {processed} files copied to {dst_dir}")
