from plugin_base import PluginBase, input_path
from pathlib import Path

class CheckRelax312(PluginBase):
    name = "Relaxation Result Check"
    category = "Result Analysis"

    def run(self):
        parent_dir = input_path("Enter parent directory to check relaxation results: ").strip()
        parent_path = Path(parent_dir)
        if not parent_path.exists():
            print(f"[Error] Parent directory {parent_dir} not found.")
            input("Press Enter to return...")
            return

        print("\n[Relaxation Result Check]")
        for sub in sorted(parent_path.iterdir()):
            if sub.is_dir():
                outcar = sub / "OUTCAR"
                if outcar.exists():
                    with open(outcar, "r", errors="ignore") as f:
                        lines = f.readlines()[-50:]
                    found = any("reached required accuracy - stopping structural energy minimisation" in l for l in lines)
                    if found:
                        print(f"[OK]    {sub.name} converged")
                    else:
                        print(f"[Error] {sub.name} not converged")
                else:
                    print(f"[Error] OUTCAR not found in {sub.name}")

        input("\nCheck finished. Press Enter to return...")
