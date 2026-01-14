from plugin_base import PluginBase, input_path, input_text
import os
import re
from pathlib import Path

class EffectiveMassScreening422(PluginBase):
    name = "Effective Mass Screening"
    category = "High-throughput Screen"

    def run(self):
        print("=== Effective Mass Screening ===")
        
        # 获取当前工作目录
        current_dir = Path.cwd()
        print(f"Current working directory: {current_dir}")
        
        # 检查result文件夹是否存在
        result_dir = current_dir / "result"
        if not result_dir.exists():
            print(f"[Error] 'result' directory not found in current path.")
            print("Please create a 'result' directory and place effective_masses_*.dat files in it.")
            input("Press Enter to continue...")
            return
        
        # 获取质量阈值
        threshold_str = input_text("Enter mass threshold (default 0.1): ").strip()
        try:
            threshold = float(threshold_str) if threshold_str else 0.1
        except ValueError:
            print("[Error] Invalid threshold. Using default 0.1")
            threshold = 0.1
        
        # 处理电子和空穴有效质量文件
        electron_file = result_dir / "effective_masses_electron.dat"
        hole_file = result_dir / "effective_masses_hole.dat"
        
        results = []
        
        print(f"\nSearching for effective mass files...")
        print(f"Search path: {result_dir}")
        
        if electron_file.exists():
            print(f"✓ Found electron mass file: {electron_file.name}")
            electron_results = self.process_mass_file(electron_file, threshold, "Electron")
            results.extend(electron_results)
        else:
            print(f"✗ Electron mass file not found: {electron_file.name}")
        
        if hole_file.exists():
            print(f"✓ Found hole mass file: {hole_file.name}")
            hole_results = self.process_mass_file(hole_file, threshold, "Hole")
            results.extend(hole_results)
        else:
            print(f"✗ Hole mass file not found: {hole_file.name}")
        
        if not results:
            print("\n[Info] No data found below the threshold.")
            input("Press Enter to continue...")
            return
        
        # 生成输出文件
        self.generate_output_files(result_dir, results, threshold)
        print(f"\n=== Processing completed ===")
        print(f"Results saved in: {result_dir}")
        input("Press Enter to continue...")

    def process_mass_file(self, file_path, threshold, carrier_type):
        """
        Process effective mass file and filter entries with min mass below threshold
        """
        results = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # Skip comments and find data start
            data_started = False
            id_idx = mass_x_idx = mass_y_idx = dir_idx = -1
            
            print(f"  Processing {carrier_type} data...")
            
            for line in lines:
                line = line.strip()
                
                # Skip empty lines and comments
                if not line or line.startswith('#'):
                    # Check header line to determine column positions
                    if "Simple_ID" in line and "Mass_m->X" in line and "Mass_m->Y" in line:
                        data_started = True
                        # Parse column headers
                        headers = re.split(r'\s+', line.replace('#', '').strip())
                        try:
                            id_idx = headers.index("Simple_ID")
                            mass_x_idx = headers.index("Mass_m->X")
                            mass_y_idx = headers.index("Mass_m->Y")
                            dir_idx = headers.index("Directory")
                            print(f"    Found data columns: Simple_ID, Mass_m->X, Mass_m->Y, Directory")
                        except ValueError as e:
                            print(f"    [Error] Could not find expected columns in header: {e}")
                            return []
                    continue
                
                # Process data lines
                if data_started or not line.startswith('#'):
                    data_started = True
                    parts = re.split(r'\s+', line)
                    
                    if len(parts) >= 4 and id_idx >= 0:
                        try:
                            simple_id = parts[id_idx]
                            mass_x = float(parts[mass_x_idx])
                            mass_y = float(parts[mass_y_idx])
                            directory = parts[dir_idx]
                            
                            # Find minimum effective mass
                            min_mass = min(mass_x, mass_y)
                            direction = "X" if mass_x <= mass_y else "Y"
                            mass_value = mass_x if mass_x <= mass_y else mass_y
                            
                            # Check if below threshold
                            if min_mass < threshold:
                                results.append({
                                    'simple_id': simple_id,
                                    'min_mass': min_mass,
                                    'mass_value': mass_value,
                                    'direction': direction,
                                    'directory': directory,
                                    'carrier_type': carrier_type
                                })
                                print(f"    ✓ {simple_id}: {mass_value:.6f}({direction}) {carrier_type}")
                                
                        except (ValueError, IndexError) as e:
                            print(f"    [Warning] Skipping malformed line: {line} - Error: {e}")
                            continue
        
        except Exception as e:
            print(f"    [Error] Failed to process {file_path}: {e}")
            return []
        
        print(f"    Found {len(results)} entries below threshold {threshold}")
        return results

    def generate_output_files(self, result_dir, results, threshold):
        """
        Generate filtered output files
        """
        # Separate by carrier type
        electron_results = [r for r in results if r['carrier_type'] == 'Electron']
        hole_results = [r for r in results if r['carrier_type'] == 'Hole']
        
        print(f"\nGenerating output files...")
        
        # Generate electron effective mass output file
        if electron_results:
            output_file_electron = result_dir / f"filtered_electron_masses_{threshold:.3f}.dat"
            self.write_output_file(output_file_electron, electron_results, threshold, "Electron")
            print(f"✓ Generated electron mass file: {output_file_electron.name}")
        
        # Generate hole effective mass output file
        if hole_results:
            output_file_hole = result_dir / f"filtered_hole_masses_{threshold:.3f}.dat"
            self.write_output_file(output_file_hole, hole_results, threshold, "Hole")
            print(f"✓ Generated hole mass file: {output_file_hole.name}")
        
        # Generate combined file (both electron and hole)
        if results:
            output_file_combined = result_dir / f"filtered_effective_masses_{threshold:.3f}.dat"
            self.write_combined_output_file(output_file_combined, results, threshold)
            print(f"✓ Generated combined file: {output_file_combined.name}")

    def write_output_file(self, output_file, results, threshold, carrier_type):
        """
        Write output file for single carrier type
        """
        with open(output_file, 'w', encoding='utf-8') as f:
            # Write file header
            f.write(f"# Filtered Effective Masses - {carrier_type} (Threshold: {threshold})\n")
            f.write(f"# Simple_ID\tMin_Mass\tDirection\tCarrier_Type\tDirectory\n")
            
            # Write data
            for result in results:
                f.write(f"{result['simple_id']}\t{result['mass_value']:.6f}({result['direction']})\t{result['carrier_type']}\t{result['directory']}\n")

    def write_combined_output_file(self, output_file, results, threshold):
        """
        Write combined output file (both electron and hole)
        """
        with open(output_file, 'w', encoding='utf-8') as f:
            # Write file header
            f.write(f"# Filtered Effective Masses - Combined (Threshold: {threshold})\n")
            f.write(f"# Simple_ID\tMin_Mass\tDirection\tCarrier_Type\tDirectory\n")
            
            # Write data
            for result in results:
                f.write(f"{result['simple_id']}\t{result['mass_value']:.6f}({result['direction']})\t{result['carrier_type']}\t{result['directory']}\n")

if __name__ == "__main__":
    plugin = EffectiveMassScreening422()
    plugin.run()