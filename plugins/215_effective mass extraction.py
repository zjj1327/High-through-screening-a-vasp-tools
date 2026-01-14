# plugins/215_effective mass extraction.py
from plugin_base import PluginBase, input_path, input_text
import os
import re
import subprocess
from pathlib import Path

class EffectiveMassExtraction215(PluginBase):
    name = "Effective Mass Extraction"
    category = "File Extraction"

    def run(self):
        print("=== Effective Mass Extraction ===")
        
        # Get source directory
        src_dir = input_path("Enter source parent directory: ").strip()
        src_path = Path(src_dir)
        if not src_path.exists():
            print(f"[Error] Directory {src_dir} does not exist.")
            return

        # Choose VBM or CBM
        point_type = input_text("Extract Electron (CBM) or Hole (VBM) masses? (e/h): ").strip().lower()
        if point_type not in ['e', 'h']:
            print("[Error] Please enter 'e' for Electron (CBM) or 'h' for Hole (VBM)")
            return
        
        mass_type = "Electron" if point_type == 'e' else "Hole"
        print(f"Will extract {mass_type} effective masses")

        # Process all subdirectories
        self.process_subdirectories(src_path, mass_type)
        print(f"\n=== Effective mass extraction completed ===")

    def extract_simple_id(self, directory_name):
        """Extract Simple ID from directory name (e.g., 0028 from 0028_W1Si2As2P2)"""
        match = re.match(r'^(\d+)', directory_name)
        if match:
            return match.group(1)
        else:
            return directory_name  # 如果没有数字前缀，返回完整目录名

    def extract_direction_names(self, vaspkit_output):
        """Extract direction names from vaspkit output (e.g., m->X, m->Y)"""
        directions = []
        lines = vaspkit_output.split('\n')
        
        for line in lines:
            if "K-Path Index" in line:
                # Example: "K-Path Index 1: m->X        0.990 (1.1E-06)      -0.302 (3.5E-07)"
                parts = line.split(':')
                if len(parts) >= 2:
                    direction_part = parts[1].split()
                    if direction_part:
                        direction_name = direction_part[0]  # e.g., "m->X"
                        directions.append(direction_name)
        
        return directions if len(directions) == 2 else ["m->X", "m->Y"]  # 默认值

    def process_subdirectories(self, src_path, mass_type):
        processed_count = 0
        error_count = 0
        results = []

        for item in src_path.iterdir():
            if item.is_dir():
                simple_id = self.extract_simple_id(item.name)
                print(f"\nProcessing directory: {item.name} (Simple ID: {simple_id})")
                try:
                    # Step 1: Check if INPUT.in exists
                    input_file = item / "INPUT.in"
                    if not input_file.exists():
                        print(f"  [Skip] No INPUT.in file found in {item.name}")
                        continue

                    # Step 2: Modify INPUT.in - change first line from 1 to 2
                    self.modify_input_file(input_file)
                    print(f"  [Success] Modified INPUT.in in {item.name}")

                    # Step 3: Run vaspkit 913
                    vaspkit_output = self.run_vaspkit_913(item)
                    if vaspkit_output:
                        print(f"  [Success] Ran vaspkit 913 in {item.name}")
                        
                        # Extract direction names
                        directions = self.extract_direction_names(vaspkit_output)
                        
                        # Step 4: Extract effective masses from vaspkit output
                        masses = self.extract_effective_masses(vaspkit_output, mass_type)
                        if masses and len(directions) == 2:
                            results.append({
                                'simple_id': simple_id,
                                'directory': item.name,
                                'direction1': directions[0],
                                'direction2': directions[1],
                                'mass1': masses[0],
                                'mass2': masses[1]
                            })
                            print(f"  [Success] Extracted {mass_type} masses: {masses[0]:.6f} ({directions[0]}), {masses[1]:.6f} ({directions[1]})")
                            processed_count += 1
                        else:
                            print(f"  [Warning] Could not extract {mass_type} masses from vaspkit output")
                            print(f"  [Debug] vaspkit output sample:")
                            lines = vaspkit_output.split('\n')
                            for line in lines:
                                if "K-Path Index" in line or "Effective-Mass" in line:
                                    print(f"    {line}")
                            error_count += 1
                    else:
                        print(f"  [Error] Failed to run vaspkit 913 in {item.name}")
                        error_count += 1

                except Exception as e:
                    print(f"  [Error] Failed to process {item.name}: {e}")
                    error_count += 1

        # Step 5: Save results to result folder in current directory
        if results:
            self.save_results(results, mass_type)
            print(f"\n=== Summary ===")
            print(f"Successfully processed: {processed_count}")
            print(f"Errors: {error_count}")
        else:
            print(f"\n[Warning] No effective masses were extracted from any directory")

    def modify_input_file(self, input_file):
        """Modify INPUT.in - change first line from 1 to 2"""
        try:
            with open(input_file, 'r') as f:
                lines = f.readlines()
            
            if lines and lines[0].strip() == '1':
                lines[0] = '2\n'
                
            with open(input_file, 'w') as f:
                f.writelines(lines)
                
        except Exception as e:
            raise Exception(f"Failed to modify INPUT.in: {e}")

    def run_vaspkit_913(self, directory):
        """Run vaspkit 913 function to calculate effective masses and return output"""
        try:
            original_cwd = os.getcwd()
            os.chdir(directory)
            
            # Check if vaspkit is available
            result = subprocess.run(['which', 'vaspkit'], capture_output=True, text=True)
            if result.returncode != 0:
                print(f"    [Error] vaspkit not found in PATH")
                os.chdir(original_cwd)
                return None

            # Check if required files exist
            required_files = ['POSCAR', 'INPUT.in']
            for file in required_files:
                if not Path(file).exists():
                    print(f"    [Error] Required file {file} not found in {directory}")
                    os.chdir(original_cwd)
                    return None

            # Run vaspkit 913
            print(f"    Running vaspkit 913...")
            cmd = "echo -e '913\\n' | vaspkit"
            process = subprocess.run(cmd, shell=True, capture_output=True, text=True, executable='/bin/bash')
            
            if process.returncode != 0:
                # Try alternative method
                print(f"    Trying alternative method...")
                with open('vaspkit_input.txt', 'w') as f:
                    f.write("913\n")
                
                process = subprocess.run('vaspkit < vaspkit_input.txt', shell=True, capture_output=True, text=True)
                
                # Clean up temporary file
                if Path('vaspkit_input.txt').exists():
                    Path('vaspkit_input.txt').unlink()
            
            # Check if vaspkit ran successfully by checking output
            if "Effective-Mass is obtained by fitting a third order polynomial" in process.stdout:
                print(f"    ✓ Vaspkit 913 completed successfully")
                # Print the relevant output section
                self.print_effective_mass_output(process.stdout)
                os.chdir(original_cwd)
                return process.stdout
            else:
                print(f"    [Error] Vaspkit 913 did not complete successfully")
                print(f"    vaspkit stdout (last 20 lines):")
                for line in process.stdout.split('\n')[-20:]:
                    print(f"      {line}")
                os.chdir(original_cwd)
                return None

        except Exception as e:
            print(f"    [Error] Failed to run vaspkit 913: {e}")
            import traceback
            traceback.print_exc()
            os.chdir(original_cwd)
            return None

    def print_effective_mass_output(self, vaspkit_output):
        """Print the effective mass results from vaspkit output"""
        lines = vaspkit_output.split('\n')
        in_section = False
        printed_lines = 0
        
        for line in lines:
            if "Effective-Mass (in m0)" in line:
                in_section = True
                print(f"    {line}")
                printed_lines += 1
            elif in_section and printed_lines > 0:
                if "K-Path Index" in line:
                    print(f"    {line}")
                    printed_lines += 1
                if printed_lines >= 3:  # Header + 2 paths
                    break

    def extract_effective_masses(self, vaspkit_output, mass_type):
        """Extract effective masses from vaspkit output (without precision values in parentheses)"""
        try:
            # Parse the effective mass values from the provided output
            lines = vaspkit_output.split('\n')
            masses = []
            
            for line in lines:
                if "K-Path Index" in line:
                    # Example line: "K-Path Index 1: m->X        0.990 (1.1E-06)      -0.302 (3.5E-07)"
                    # Remove content in parentheses first
                    clean_line = re.sub(r'\([^)]*\)', '', line)
                    parts = clean_line.split()
                    
                    # Debug: print the parsed parts
                    print(f"    [Debug] Parsed line parts: {parts}")
                    
                    if mass_type == "Electron":
                        # For Electron masses, look for positive values (typically at index 4-5)
                        for i, part in enumerate(parts):
                            try:
                                mass_value = float(part)
                                if mass_value > 0:  # Electron masses are positive
                                    masses.append(mass_value)
                                    print(f"    [Debug] Found Electron mass: {mass_value} at index {i}")
                                    break
                            except ValueError:
                                continue
                    else:  # Hole mass
                        # For Hole masses, look for negative values (typically at index 6-7)
                        for i, part in enumerate(parts):
                            try:
                                mass_value = float(part)
                                if mass_value < 0:  # Hole masses are negative
                                    # Convert to positive value for storage
                                    masses.append(abs(mass_value))
                                    print(f"    [Debug] Found Hole mass: {mass_value} (stored as {abs(mass_value)}) at index {i}")
                                    break
                            except ValueError:
                                continue
            
            # We should have exactly 2 masses (for 2 k-paths)
            if len(masses) == 2:
                return masses
            else:
                print(f"    [Warning] Expected 2 masses but found {len(masses)}")
                print(f"    [Debug] Masses found: {masses}")
                return None
                
        except Exception as e:
            print(f"    [Error] Failed to extract effective masses: {e}")
            return None

    def save_results(self, results, mass_type):
        """Save effective mass results to result folder in current directory"""
        # Create result folder if it doesn't exist
        result_dir = Path("result")
        result_dir.mkdir(exist_ok=True)
        
        output_file = result_dir / f"effective_masses_{mass_type.lower()}.dat"
        
        try:
            # Sort results by Simple ID (numerically if possible)
            def sort_key(x):
                try:
                    return int(x['simple_id'])
                except ValueError:
                    return float('inf')  # 非数字的放在最后
            
            sorted_results = sorted(results, key=sort_key)
            
            with open(output_file, 'w') as f:
                f.write(f"# Effective Mass Extraction Results - {mass_type} masses\n")
                f.write(f"# Simple_ID\tMass_{sorted_results[0]['direction1']}\tMass_{sorted_results[0]['direction2']}\tDirectory\n")
                
                for result in sorted_results:
                    f.write(f"{result['simple_id']}\t{result['mass1']:.6f}\t{result['mass2']:.6f}\t{result['directory']}\n")
            
            print(f"\nResults saved to: {output_file}")
            print(f"Format: Simple_ID, Mass_{sorted_results[0]['direction1']}, Mass_{sorted_results[0]['direction2']}, Directory_Name")
            
            # 显示前几个结果作为预览
            print(f"\nFirst few results:")
            print(f"Simple_ID\tMass_{sorted_results[0]['direction1']}\tMass_{sorted_results[0]['direction2']}")
            for result in sorted_results[:5]:
                print(f"{result['simple_id']}\t\t{result['mass1']:.6f}\t{result['mass2']:.6f}")
            if len(sorted_results) > 5:
                print(f"... and {len(sorted_results) - 5} more")
            
        except Exception as e:
            print(f"[Error] Failed to save results to {output_file}: {e}")