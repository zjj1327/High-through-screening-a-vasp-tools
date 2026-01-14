# 331_replace_incar.py (去掉 dry-run，加速版)
from plugin_base import PluginBase, input_path, input_text
from pathlib import Path
import re, shutil, datetime

def find_case_insensitive(folder: Path, name: str):
    name_l = name.lower()
    for p in folder.iterdir():
        if p.name.lower() == name_l:
            return p
    return None

def find_subfolder_by_prefix(parent: Path, prefix: str):
    pref_l = prefix.lower()
    candidates = []
    for p in parent.iterdir():
        if p.is_dir() and p.name.lower().startswith(pref_l):
            candidates.append(p)
    if not candidates:
        return None
    return sorted(candidates, key=lambda x: x.name)[0]

class ReplaceIncarFast(PluginBase):
    name = "Replace INCAR in subfolders using local INCAR.bak (fast)"
    category = "High-throughput Calculation"

    def run(self):
        src_dir = input_path("Enter parent directory (relative/absolute): ").strip()
        start_prefix_text = input_text("Enter start prefix (e.g. 1000): ").strip()
        end_prefix_text = input_text("Enter end prefix (e.g. 2000): ").strip()

        cwd = Path().cwd()
        src_path = Path(src_dir)
        incar_bak = cwd / "INCAR.bak"
        if not incar_bak.exists():
            raise FileNotFoundError(f"INCAR.bak not found in {cwd}")

        with open(incar_bak, "r", encoding="utf-8", errors="ignore") as f:
            bak_lines = f.readlines()

        encut_expr = None
        for line in bak_lines:
            if line.strip().upper().startswith("ENCUT"):
                encut_expr = line.strip()
                break
        if not encut_expr:
            raise RuntimeError("INCAR.bak missing ENCUT setting")

        start_prefix = int(start_prefix_text)
        end_prefix = int(end_prefix_text)

        processed = 0
        for num in range(start_prefix, end_prefix + 1):
            prefix = f"{num:04d}"
            folder = src_path / prefix
            if not folder.exists():
                folder = find_subfolder_by_prefix(src_path, prefix)
                if not folder:
                    continue

            incar_file = find_case_insensitive(folder, "INCAR")
            potcar_file = find_case_insensitive(folder, "POTCAR")
            if not incar_file or not potcar_file:
                continue

            with open(potcar_file, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            enmax_matches = re.findall(r'ENMAX\s*=\s*([0-9]+(?:\.[0-9]+)?)', content, flags=re.IGNORECASE)
            if not enmax_matches:
                continue
            enmax = max(float(x) for x in enmax_matches)

            # 计算 ENCUT
            match_add = re.match(r"(?i)ENCUT\s*=\s*ENMAX\+([0-9.]+)", encut_expr)
            match_mul = re.match(r"(?i)ENCUT\s*=\s*ENMAX\*([0-9.]+)", encut_expr)
            if match_add:
                delta = float(match_add.group(1))
                encut = int(((enmax + delta) + 9) // 10 * 10)
            elif match_mul:
                factor = float(match_mul.group(1))
                encut = int(((enmax * factor) + 9) // 10 * 10)
            else:
                continue

            # 写入新 INCAR
            new_lines = []
            for line in bak_lines:
                if line.strip().upper().startswith("ENCUT"):
                    new_lines.append(f"ENCUT = {encut}\n")
                else:
                    new_lines.append(line)

            # 备份原始 INCAR
            backup = folder / "INCAR.orig"
            if backup.exists():
                ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
                backup = folder / f"INCAR.orig.{ts}"
            shutil.copy2(incar_file, backup)

            with open(incar_file, "w", encoding="utf-8") as f:
                f.writelines(new_lines)

            print(f"{folder.name}: INCAR replaced, ENCUT={encut}")
            processed += 1

        print(f"Done. Total replaced: {processed}")

if __name__ == "__main__":
    ReplaceIncarFast().run()
