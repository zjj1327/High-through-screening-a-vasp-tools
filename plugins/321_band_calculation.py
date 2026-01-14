from plugin_base import PluginBase, input_path, input_text
import os, re, shutil, subprocess
from pathlib import Path

def _extract_enmax_from_potcar(potcar_path: Path):
    enmax = None
    try:
        with open(potcar_path, "r") as f:
            for line in f:
                if "ENMAX" in line:
                    try:
                        # try to parse like: ENMAX = 400.0 ; ...
                        val = float(line.split("=")[1].split(";")[0].strip().split()[0])
                        if enmax is None or val > enmax:
                            enmax = val
                    except Exception:
                        continue
    except Exception:
        pass
    return enmax

def _round_up_to_10(x):
    return int(((x) + 9) // 10 * 10)

class BandCalculation321(PluginBase):
    name = "Band Structure Calculation"
    category = "High-throughput Calculation"

    def run(self):
        src_dir = input_path("Enter source directory: ").strip()
        dst_dir = input_path("Enter destination directory: ").strip()
        kpoints_n = input_text("Enter number of points for KPOINTS path (default 20, e.g. 40/80): ").strip()
        if not kpoints_n:
            kpoints_n = "20"

        cwd = Path(os.getcwd())
        src_path = Path(src_dir)
        dst_path = Path(dst_dir)
        dst_path.mkdir(parents=True, exist_ok=True)

        # check INCAR.bak exists in current working directory (the controller dir)
        bak_file = cwd / "INCAR.bak"
        if not bak_file.exists():
            print("\n[Error] INCAR.bak not found in current directory.")
            input("Press Enter to return to menu...")
            return

        with open(bak_file, "r") as f:
            bak_lines = f.readlines()

        # find subdirectories in source
        subdirs = [d for d in src_path.iterdir() if d.is_dir()]
        if not subdirs:
            print("No subdirectories found in source directory.")
            input("Press Enter to return to menu...")
            return

        for d in subdirs:
            dst_sub = dst_path / d.name
            dst_sub.mkdir(parents=True, exist_ok=True)

            # copy POSCAR/POTCAR/CHGCAR from source subdir if present
            for fname in ["POSCAR", "POTCAR", "CHGCAR"]:
                src_f = d / fname
                if src_f.exists():
                    shutil.copy(src_f, dst_sub / fname)

            # ensure POSCAR exists in dst_sub before attempting POTCAR generation
            if not (dst_sub / "POTCAR").exists():
                if (dst_sub / "POSCAR").exists():
                    # generate POTCAR using vaspkit 101 (like your previous flow)
                    try:
                        os.chdir(dst_sub)
                        subprocess.run("printf '101\nSR\n' | vaspkit > /dev/null", shell=True, check=True)
                    except subprocess.CalledProcessError:
                        print(f"[Error] vaspkit failed to generate POTCAR in {dst_sub}. Skipping this task.")
                        os.chdir(cwd)
                        continue
                    finally:
                        os.chdir(cwd)
                else:
                    print(f"[Error] POSCAR not found in {d} and no POTCAR available. Skipping {d.name}.")
                    continue

            # parse ENMAX from POTCAR (needed only if ENCUT expression uses ENMAX)
            potcar_path = dst_sub / "POTCAR"
            enmax = _extract_enmax_from_potcar(potcar_path)
            if enmax is None:
                # If ENMAX can't be obtained, we still may copy INCAR.bak directly but warn
                print(f"[Warning] Cannot extract ENMAX in {dst_sub}; ENCUT expressions using ENMAX cannot be evaluated.")

            # Prepare INCAR content: if INCAR.bak contains ENCUT expressions referencing ENMAX, replace them
            encut_line_index = None
            for idx, line in enumerate(bak_lines):
                if re.match(r"\s*ENCUT\s*=", line, flags=re.I):
                    encut_line_index = idx
                    break

            new_incar_lines = bak_lines.copy()
            if encut_line_index is not None:
                encut_line = bak_lines[encut_line_index].strip()
                # try ENMAX + delta
                m_add = re.search(r"ENMAX\s*\+\s*([0-9.]+)", encut_line, flags=re.I)
                m_mul = re.search(r"ENMAX\s*\*\s*([0-9.]+)", encut_line, flags=re.I)
                if m_add and enmax is not None:
                    delta = float(m_add.group(1))
                    encut_val = _round_up_to_10(enmax + delta)
                    new_incar_lines[encut_line_index] = f"ENCUT = {encut_val}\n"
                elif m_mul and enmax is not None:
                    factor = float(m_mul.group(1))
                    encut_val = _round_up_to_10(enmax * factor)
                    new_incar_lines[encut_line_index] = f"ENCUT = {encut_val}\n"
                else:
                    # ENCUT line exists but either uses ENMAX but we couldn't parse ENMAX or format unrecognized
                    if ("ENMAX" in encut_line.upper()) and enmax is None:
                        print(f"[Error] ENCUT expression uses ENMAX but ENMAX not available in POTCAR for {dst_sub}.")
                        print("Skipping this task.")
                        continue
                    # otherwise ENCUT is probably numeric or other format -> keep as-is (no action)
            else:
                # no ENCUT line: just copy bak as-is (user-provided INCAR.bak lacks ENCUT)
                print(f"[Warning] INCAR.bak has no ENCUT line; will copy INCAR.bak as-is into {dst_sub}")

            # write INCAR (either replaced or original)
            try:
                shutil.copyfile(bak_file, dst_sub / "INCAR")  # write original first
                # if we replaced ENCUT, overwrite with new_incar_lines
                if encut_line_index is not None and ( (m_add and enmax is not None) or (m_mul and enmax is not None) ):
                    with open(dst_sub / "INCAR", "w") as f:
                        f.writelines(new_incar_lines)
            except Exception as e:
                print(f"[Error] Failed to write INCAR for {dst_sub}: {e}")
                continue

            # Step: generate KPOINTS via vaspkit 302
            try:
                os.chdir(dst_sub)
                subprocess.run("printf '302\n' | vaspkit > /dev/null", shell=True, check=True)
            except subprocess.CalledProcessError:
                print(f"[Error] vaspkit 302 failed in {dst_sub}. Skipping this task.")
                os.chdir(cwd)
                continue

            # check KPATH.in (use relative path because we are in dst_sub)
            kpath_file = Path("KPATH.in")
            if kpath_file.exists():
                try:
                    with open(kpath_file, "r") as f:
                        lines = f.readlines()
                    if len(lines) >= 2:
                        lines[1] = f"{kpoints_n}\n"
                        with open("KPOINTS", "w") as f:
                            f.writelines(lines)
                    else:
                        print(f"[Warning] KPATH.in in {dst_sub} is too short.")
                except Exception as e:
                    print(f"[Error] Failed to convert KPATH.in -> KPOINTS in {dst_sub}: {e}")
            else:
                print(f"[Error] KPATH.in not generated in {dst_sub}")

            # restore cwd
            os.chdir(cwd)
            print(f"Band calculation setup done for {d.name}")

        input("\nAll tasks finished. Press Enter to return to menu...")
        return
