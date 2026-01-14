from plugin_base import PluginBase, input_path, input_text
from pathlib import Path
import os

class VacuumAdjust(PluginBase):
    name = "Vacuum Layer Adjustment"
    category = "Structure Processing"

    def run(self):
        src_dir = input_path("Enter source directory: ").strip()
        dst_dir = input_path("Enter destination directory: ").strip()
        vacuum_thickness = float(input_text("Enter vacuum thickness (Angstrom): ").strip())

        src_path = Path(src_dir)
        dst_path = Path(dst_dir)
        dst_path.mkdir(parents=True, exist_ok=True)

        processed = 0
        skipped = 0

        files = []
        for root, dirs, filenames in os.walk(src_path):
            for fn in filenames:
                if fn.endswith(".vasp") or fn == "CONTCAR":
                    rel_path = Path(root).relative_to(src_path)
                    files.append((rel_path, fn))

        for rel_path, fn in sorted(files):
            src_file = src_path / rel_path / fn
            try:
                with open(src_file, "r") as f:
                    lines = f.readlines()
                if len(lines) < 8:
                    print(f"Skipped (too few lines): {src_file}")
                    skipped += 1
                    continue
                old_c = float(lines[4].split()[2])
                # collect z-coordinates
                z_values = []
                coord_start = None
                for i, line in enumerate(lines[7:], 7):
                    if "Direct" in line or "Cartesian" in line:
                        coord_start = i + 1
                        break
                if coord_start is None:
                    print(f"Skipped (no coordinates): {src_file}")
                    skipped += 1
                    continue
                for line in lines[coord_start:]:
                    parts = line.split()
                    if len(parts) >= 3:
                        try:
                            z_values.append(float(parts[2]))
                        except:
                            pass
                if not z_values:
                    skipped += 1
                    continue
                z_range = max(z_values) - min(z_values)
                new_c = z_range * old_c + vacuum_thickness
                lines[4] = f"   {lines[4].split()[0]}   {lines[4].split()[1]}   {new_c:.16f}\n"

                out_dir = dst_path / rel_path
                out_dir.mkdir(parents=True, exist_ok=True)
                out_file = out_dir / (fn if fn.endswith(".vasp") else fn + ".vasp")
                with open(out_file, "w") as f:
                    f.writelines(lines)
                print(f"Processed: {src_file} -> {out_file}")
                processed += 1
            except Exception as e:
                print(f"Error processing {src_file}: {e}")
                skipped += 1

        print(f"\nFinished. Processed {processed} files, skipped {skipped}.")
