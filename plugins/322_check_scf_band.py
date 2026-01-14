from plugin_base import PluginBase, input_path
from pathlib import Path

class CheckSCFBand322(PluginBase):
    name = "SCF / Band Convergence Check"
    category = "Result Analysis"

    def run(self):
        parent_dir = input_path("Enter parent directory to check SCF/Band results: ").strip()
        parent_path = Path(parent_dir)
        if not parent_path.exists():
            print(f"[Error] Parent directory {parent_dir} not found.")
            input("Press Enter to return...")
            return

        print("\n[SCF / Band Convergence Check]")
        for sub in sorted(parent_path.iterdir()):
            if sub.is_dir():
                oszicar = sub / "OSZICAR"
                if oszicar.exists():
                    with open(oszicar, "r", errors="ignore") as f:
                        lines = f.readlines()
                    if not lines:
                        print(f"[Error] Empty OSZICAR in {sub.name}")
                        continue
                    last_line = lines[-1].strip()
                    if "E0=" in last_line:
                        print(f"[OK]    {sub.name} converged")
                    else:
                        print(f"[Error] {sub.name} not converged, last line: {last_line}")
                else:
                    print(f"[Error] OSZICAR not found in {sub.name}")

        input("\nCheck finished. Press Enter to return...")
