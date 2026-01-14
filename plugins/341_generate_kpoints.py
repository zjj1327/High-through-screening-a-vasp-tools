from plugin_base import PluginBase, input_path, input_text
from pathlib import Path
import shutil


class GenerateKpoints341(PluginBase):
    name = "Generate KPOINTS"
    category = "High-throughput Calculation"

    def run(self):
        src_dir = input_path("Enter source directory: ").strip()
        start_prefix = int(input_text("Enter start prefix (e.g. 1000): ").strip())
        end_prefix = int(input_text("Enter end prefix (e.g. 2000): ").strip())

        # KPOINTS 类型选择
        kpoint_type = input_text("Enter KPOINTS type (1 for Uniform, 2 for Band Calculation): ").strip()
        if kpoint_type not in ['1', '2']:
            print("[Error] Invalid KPOINTS type. Use 1 for Uniform and 2 for Band Calculation.")
            return

        src_path = Path(src_dir)
        if not src_path.exists():
            print(f"[Error] Directory {src_dir} does not exist.")
            return

        # 均匀撒点 KPOINTS
        def generate_uniform_kpoints():
            return [
                "Automatic mesh\n",
                "0 0 0\n",
                "Monkhorst-Pack\n",
                "10 10 10\n"
            ]

        # 能带撒点 KPOINTS
        def generate_band_kpoints():
            return [
                "Band structure calculation\n",
                "0 0 0\n",
                "Gamma\n",
                "20 20 20\n"
            ]

        # 根据选择生成 KPOINTS
        if kpoint_type == "1":
            kpoints_content = generate_uniform_kpoints()
        else:
            kpoints_content = generate_band_kpoints()

        # 遍历文件夹范围
        for num in range(start_prefix, end_prefix + 1):
            folder_name = f"{num:04d}"
            folder_path = src_path / folder_name
            kpoints_file = folder_path / "KPOINTS"

            if folder_path.exists():
                print(f"Generating KPOINTS in {folder_name}...")

                with open(kpoints_file, "w") as f:
                    f.writelines(kpoints_content)

        print("[Done] KPOINTS files generated.")
