from plugin_base import PluginBase, input_path, input_text
from pathlib import Path
import os
import subprocess
import shutil  # 在顶部导入shutil

class PowerFactorCalc313(PluginBase):
    name = "Power Factor Calculation"
    category = "High-throughput Calculation"

    def run(self):
        # 获取输入参数
        source_parent_dir = input_path("Enter source parent directory (contains subdirectories to process): ").strip()
        source_path = Path(source_parent_dir)
        if not source_path.exists():
            print(f"[Error] Source directory {source_parent_dir} does not exist.")
            return

        target_parent_dir = input_path("Enter target parent directory (to copy and process subdirectories): ").strip()
        target_path = Path(target_parent_dir)
        target_path.mkdir(parents=True, exist_ok=True)

        job_name = input_text("Enter job name: ").strip()
        if not job_name:
            print("[Error] Job name cannot be empty.")
            return

        node_name = input_text("Enter node name (e.g., c01): ").strip()
        if not node_name:
            print("[Error] Node name cannot be empty.")
            return

        conda_env = input_text("Enter conda environment name (e.g., BzT): ").strip()
        if not conda_env:
            print("[Error] Conda environment name cannot be empty.")
            return

        # 温度输入
        temperature = input_text("Enter temperature (K, e.g., 300): ").strip()
        if not temperature.isdigit():
            print("[Error] Temperature must be a positive number.")
            return

        # 节点配置
        node_type = "normal"  # 默认节点类型
        cores_per_job = 2     # 每个任务核心数
        total_cores = 80      # 节点总核心数

        # 获取源目录下所有子目录
        subdirs = []
        for item in source_path.iterdir():
            if item.is_dir():
                subdirs.append(item.name)

        if not subdirs:
            print(f"[Error] No subdirectories found in {source_path}")
            return

        print(f"\nFound {len(subdirs)} subdirectories to process:")
        for subdir in subdirs:
            print(f"  - {subdir}")

        confirm = input_text(f"\nProceed with processing {len(subdirs)} subdirectories? (y/n): ").strip().lower()
        if confirm != 'y':
            print("Operation cancelled.")
            return

        # 为每个子目录创建Slurm作业
        job_count = 0
        for subdir in subdirs:
            source_subdir = source_path / subdir
            target_subdir = target_path / subdir
            
            # 复制子目录到目标位置
            print(f"Copying {subdir} to {target_path}")
            if target_subdir.exists():
                # 如果目标目录已存在，先删除
                shutil.rmtree(target_subdir)
            shutil.copytree(source_subdir, target_subdir)
            
            # 创建Slurm作业脚本
            slurm_script = target_subdir / f"process_{subdir}.sh"
            
            script_content = f'''#!/bin/bash
#SBATCH --job-name={job_name}
#SBATCH --output={target_subdir}/slurm_%j.out
#SBATCH --error={target_subdir}/slurm_%j.err
#SBATCH --partition={node_type}
#SBATCH --nodelist={node_name}
#SBATCH --ntasks=1
#SBATCH --cpus-per-task={cores_per_job}
#SBATCH --mem=2G
#SBATCH --time=02:00:00

# 激活conda环境
source ~/.bashrc
conda activate {conda_env}

cd "{target_subdir}"

echo "Starting processing: {subdir}"
echo "Time: $(date)"
echo "Cores: {cores_per_job}"
echo "Node: {node_name}"
echo "Job name: {job_name}"
echo "Temperature: {temperature} K"

# 执行第一个命令
echo "Executing: btp2 -v interpolate . -m 5 -o {subdir}.bt2"
btp2 -v interpolate . -m 5 -o "{subdir}.bt2"

# 检查第一个命令是否成功
if [ $? -eq 0 ]; then
    echo "First command executed successfully"
    # 执行第二个命令
    echo "Executing: btp2 integrate -b 2205 -t {subdir}.bt2 {temperature}"
    btp2 integrate -b 2205 -t "{subdir}.bt2" {temperature}
    
    if [ $? -eq 0 ]; then
        echo "Second command executed successfully"
    else
        echo "Error: Second command failed"
        exit 1
    fi
else
    echo "Error: First command failed"
    exit 1
fi

echo "Completed processing: {subdir}"
echo "End time: $(date)"
'''

            with open(slurm_script, 'w') as f:
                f.write(script_content)
            
            # 赋予执行权限并提交作业
            os.chmod(slurm_script, 0o755)
            
            try:
                result = subprocess.run(['sbatch', str(slurm_script)], 
                                      capture_output=True, text=True, check=True)
                print(f"Submitted job for {subdir}: {result.stdout.strip()}")
            except subprocess.CalledProcessError as e:
                print(f"Error submitting job for {subdir}: {e}")
                continue
            
            job_count += 1
            print(f"Submitted Slurm job for {subdir} ({job_count}/{len(subdirs)})")

        # 显示监控信息
        print(f"\n[Done] All jobs submitted successfully!")
        print(f"Total jobs submitted: {job_count}")
        print(f"Job name: {job_name}")
        print(f"Target node: {node_name}")
        print(f"Temperature: {temperature} K")
        print(f"Conda environment: {conda_env}")
        print("\nMonitoring commands:")
        print(f"  squeue -n {node_name}                  # View node job queue")
        print(f"  squeue -n {node_name} -o \"%.18i %.9P %.8j %.8u %.2t %.10M %.6D %R\"  # Detailed view")
        print(f"  sacct -X -o JobID,JobName,State,Elapsed,AllocCPUS,ReqMem  # View job status")
        print(f"  scancel -n {job_name}                  # Cancel all jobs with this name")

if __name__ == "__main__":
    plugin = PowerFactorCalc313()
    plugin.run()