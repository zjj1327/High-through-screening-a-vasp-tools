from plugin_base import PluginBase, input_path, input_text
import os
from pathlib import Path
import re
import subprocess
import tempfile


class SlurmSubmit501(PluginBase):
    name = "Slurm Job Submission"
    category = "Job Submission"

    def run(self):
        base_dir = input_path("Enter base directory: ").strip()
        job_name = input_text("Enter job name: ").strip()
        start_prefix = input_text("Enter start prefix (e.g. 0001): ").strip()
        end_prefix = input_text("Enter end prefix (e.g. 0100): ").strip()
        node = input_text("Enter node name (optional, press Enter for auto): ").strip()

        base_path = Path(base_dir)
        if not base_path.exists():
            print(f"❌ Error: Directory {base_dir} does not exist.")
            return

        # 读取模板文件
        template_file = Path("SBATCH_TEMPLATE")
        if not template_file.exists():
            print("❌ Error: SBATCH_TEMPLATE not found in current directory.")
            print("Please create a file named SBATCH_TEMPLATE with your #SBATCH configuration.")
            return
        
        with open(template_file) as f:
            template_content = f.read()

        # 解析模板参数
        ntasks_per_node = self.parse_ntasks_per_node(template_content)
        partition = self.parse_partition(template_content)
        time_limit = self.parse_time_limit(template_content)
        output_file = self.parse_output_file(template_content)  # 解析输出文件
        error_file = self.parse_error_file(template_content)    # 解析错误文件
        
        # 获取VASP_EXEC路径
        vasp_exec = None
        for line in template_content.split('\n'):
            if line.strip().startswith("VASP_EXEC="):
                vasp_exec = line.strip().split('=', 1)[1].strip()
                break
        
        if not vasp_exec:
            print("❌ Error: VASP_EXEC not defined in SBATCH_TEMPLATE.")
            return

        if ntasks_per_node is None:
            print("❌ Error: --ntasks-per-node not found in SBATCH_TEMPLATE.")
            return

        print("████████████ Current Configuration ████████████")
        print(f"Compute node   : {node if node else 'Auto assignment'}")
        print(f"Base directory : {base_dir}")
        print(f"Job name       : {job_name}")
        print(f"Start prefix   : {start_prefix}")
        print(f"End prefix     : {end_prefix}")
        print(f"Partition      : {partition}")
        print(f"Tasks per node : {ntasks_per_node}")
        print(f"Time limit     : {time_limit}")
        print(f"Output file    : {output_file}")
        print(f"Error file     : {error_file}")
        print(f"VASP executable: {vasp_exec}")
        print("█████████████████████████████████")

        # 处理子目录范围
        start_num = int(start_prefix)
        end_num = int(end_prefix)
        subdirs = []
        
        for d in base_path.iterdir():
            if d.is_dir():
                # 提取目录名前缀部分
                prefix_match = re.match(r'^(\d+)', d.name)
                if prefix_match:
                    prefix = prefix_match.group(1)
                    prefix_num = int(prefix)
                    if start_num <= prefix_num <= end_num:
                        subdirs.append(d)

        # 按目录名排序
        subdirs.sort(key=lambda x: x.name)

        if not subdirs:
            print(f"❌ Error: No subdirectories found in {base_dir} between {start_prefix}-{end_prefix}")
            return

        print(f"Found {len(subdirs)} qualified directories:")
        for sub in subdirs:
            print(f"  {sub.name}")
        print("█████████████████████████████████")

        count = 0
        for sub in subdirs:
            try:
                # 为每个任务创建临时脚本文件
                with tempfile.NamedTemporaryFile(mode='w', suffix='.sh', delete=False) as temp_script:
                    # 写入模板内容
                    temp_script.write("#!/bin/bash\n")
                    
                    # 首先写入统一的作业名
                    temp_script.write(f"#SBATCH -J {job_name}\n")
                    
                    # 处理模板内容，跳过重复的参数
                    job_name_written = False
                    output_written = False
                    error_written = False
                    partition_written = False
                    ntasks_written = False
                    time_written = False
                    
                    for line in template_content.split('\n'):
                        line = line.strip()
                        
                        # 跳过注释行和空行
                        if not line or line.startswith('#'):
                            continue
                            
                        # 处理SBATCH参数
                        if line.startswith('#SBATCH'):
                            # 跳过重复的参数
                            if line.startswith('#SBATCH -J') or line.startswith('#SBATCH --job-name'):
                                if not job_name_written:
                                    temp_script.write(f"#SBATCH -J {job_name}\n")
                                    job_name_written = True
                                continue
                            elif line.startswith('#SBATCH -o') or line.startswith('#SBATCH --output'):
                                if not output_written:
                                    # 使用模板中的输出文件名，但路径指向子目录
                                    temp_script.write(f"#SBATCH -o {sub}/{output_file}\n")
                                    output_written = True
                                continue
                            elif line.startswith('#SBATCH -e') or line.startswith('#SBATCH --error'):
                                if not error_written:
                                    # 使用模板中的错误文件名，但路径指向子目录
                                    temp_script.write(f"#SBATCH -e {sub}/{error_file}\n")
                                    error_written = True
                                continue
                            elif line.startswith('#SBATCH -p') or line.startswith('#SBATCH --partition'):
                                if not partition_written and partition:
                                    temp_script.write(f"#SBATCH -p {partition}\n")
                                    partition_written = True
                                continue
                            elif '--ntasks-per-node' in line:
                                if not ntasks_written:
                                    temp_script.write(line + '\n')
                                    ntasks_written = True
                                continue
                            elif line.startswith('#SBATCH -t') or '--time' in line:
                                if not time_written and time_limit:
                                    temp_script.write(line + '\n')
                                    time_written = True
                                continue
                            else:
                                temp_script.write(line + '\n')
                        
                        # 跳过VASP_EXEC定义
                        elif line.startswith('VASP_EXEC='):
                            continue
                    
                    # 如果指定了节点，添加节点参数
                    if node:
                        temp_script.write(f"#SBATCH -w {node}\n")
                    
                    # 确保必要的参数都有默认值
                    if not output_written:
                        temp_script.write(f"#SBATCH -o {sub}/{output_file}\n")
                    if not error_written:
                        temp_script.write(f"#SBATCH -e {sub}/{error_file}\n")
                    if not partition_written and partition:
                        temp_script.write(f"#SBATCH -p {partition}\n")
                    if not ntasks_written and ntasks_per_node:
                        temp_script.write(f"#SBATCH --ntasks-per-node={ntasks_per_node}\n")
                    if not time_written and time_limit:
                        temp_script.write(f"#SBATCH -t {time_limit}\n")
                    
                    # 添加执行命令
                    temp_script.write(f"\n")
                    temp_script.write("source /home/share/intel/bin/compilervars.sh intel64\n")
                    temp_script.write(f"cd {sub}\n")
                    temp_script.write(f"mpirun -np {ntasks_per_node} {vasp_exec}\n")
                
                # 设置脚本文件权限
                os.chmod(temp_script.name, 0o755)
                
                # 提交任务
                result = subprocess.run(["sbatch", temp_script.name], 
                                      check=True, 
                                      capture_output=True, 
                                      text=True)
                
                # 删除临时脚本文件
                os.unlink(temp_script.name)
                
                print(f"✅ Submitted: {sub.name} (Node: {node if node else 'Auto'}, Tasks: {ntasks_per_node})")
                if result.stdout:
                    job_id = result.stdout.strip().split()[-1]
                    print(f"   -> Job ID: {job_id}")
                count += 1
                
            except subprocess.CalledProcessError as e:
                print(f"❌ Failed to submit {sub.name}: {e}")
                if e.stderr:
                    print(f"   -> Error: {e.stderr.strip()}")
                # 确保临时文件被删除
                if 'temp_script' in locals():
                    try:
                        os.unlink(temp_script.name)
                    except:
                        pass

        print("████████████ Job Submission Complete ████████████")
        print(f"Successfully submitted {count} jobs")
        print("Monitor command: squeue -u $USER -o \"%.10i %-25j %-8T %-10M %-10l %R\"")

    def parse_ntasks_per_node(self, template_content):
        """解析--ntasks-per-node参数"""
        for line in template_content.split('\n'):
            if '--ntasks-per-node' in line:
                match = re.search(r'--ntasks-per-node[=\s]+(\d+)', line)
                if match:
                    return int(match.group(1))
        return None

    def parse_partition(self, template_content):
        """解析分区参数"""
        for line in template_content.split('\n'):
            if line.startswith('#SBATCH -p') or '--partition' in line:
                match = re.search(r'(-p|--partition)[=\s]+(\S+)', line)
                if match:
                    return match.group(2)
        return "normal"

    def parse_time_limit(self, template_content):
        """解析时间限制参数"""
        for line in template_content.split('\n'):
            if line.startswith('#SBATCH -t') or '--time' in line:
                match = re.search(r'(-t|--time)[=\s]+(\S+)', line)
                if match:
                    return match.group(2)
        return "10-00:00:00"

    def parse_output_file(self, template_content):
        """解析输出文件名"""
        for line in template_content.split('\n'):
            if line.startswith('#SBATCH -o') or line.startswith('#SBATCH --output'):
                # 提取文件名部分
                parts = line.split()
                for i, part in enumerate(parts):
                    if part in ['-o', '--output'] and i + 1 < len(parts):
                        return parts[i + 1]
                # 如果没找到参数值，尝试用等号分割
                if '=' in line:
                    return line.split('=', 1)[1].strip()
        return "vasp.out"

    def parse_error_file(self, template_content):
        """解析错误文件名"""
        for line in template_content.split('\n'):
            if line.startswith('#SBATCH -e') or line.startswith('#SBATCH --error'):
                # 提取文件名部分
                parts = line.split()
                for i, part in enumerate(parts):
                    if part in ['-e', '--error'] and i + 1 < len(parts):
                        return parts[i + 1]
                # 如果没找到参数值，尝试用等号分割
                if '=' in line:
                    return line.split('=', 1)[1].strip()
        return "vasp.err"