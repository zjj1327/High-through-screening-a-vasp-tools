from plugin_base import PluginBase, input_path, input_text
import os
from pathlib import Path
import re

class AtomReplaceAndRename(PluginBase):
    name = "Atom Replace and Renumber"
    category = "Structure Processing"

    def run(self):
        src_dir = input_path("Enter source directory: ").strip()
        dst_dir = input_path("Enter destination directory: ").strip()
        replace_rules_input = input_text("Enter replacement rules (e.g. Si2-3 Ge, N6-7 O): ").strip()
        skip_rules_input = input_text("Enter skip rules (e.g. Sn1+Bi6-7 or Sn1*Bi6-7): ").strip()
        start_number = int(input_text("Enter start number (e.g. 100, 0 = keep original numbering): ").strip())

        # 解析替换规则
        replacements = []
        if replace_rules_input:
            print(f"Debug: Processing replacement rules: {replace_rules_input}")
            rules = replace_rules_input.split(',')
            for rule in rules:
                rule = rule.strip()
                if not rule:
                    continue
                
                print(f"Debug: Processing rule: '{rule}'")
                
                parts = rule.split()
                if len(parts) < 2:
                    print(f"Warning: Invalid rule format (not enough parts): {rule}")
                    continue
                
                element_part = parts[0]
                new_element = parts[1]
                
                element_match = re.match(r'([A-Za-z]+)(.+)', element_part)
                if not element_match:
                    print(f"Warning: Cannot parse element and numbers: {element_part}")
                    continue
                
                element = element_match.group(1)
                numbers_str = element_match.group(2)
                
                indices = set()
                number_parts = re.split(r'[-]+', numbers_str)
                print(f"Debug: number_parts = {number_parts}")
                
                for part in number_parts:
                    if part.strip():
                        try:
                            num = int(part.strip())
                            indices.add(num)
                        except ValueError:
                            print(f"Warning: Invalid number '{part}' in rule {rule}")
                            continue
                
                if not indices:
                    print(f"Warning: No valid numbers found in rule: {rule}")
                    continue
                
                indices = sorted(indices)
                print(f"Debug: Rule {element}{numbers_str} -> {new_element}, indices: {indices}")
                
                replacements.append({
                    'element': element,
                    'indices': indices,
                    'new_element': new_element
                })

        # 解析跳过规则
        skip_conditions = []
        if skip_rules_input:
            print(f"Debug: Processing skip rules: {skip_rules_input}")
            or_conditions = skip_rules_input.split('+')
            for or_condition in or_conditions:
                or_condition = or_condition.strip()
                if not or_condition:
                    continue
                
                and_conditions = or_condition.split('*')
                and_rules = []
                
                for and_condition in and_conditions:
                    and_condition = and_condition.strip()
                    if not and_condition:
                        continue
                    
                    element_match = re.match(r'([A-Za-z]+)(.+)', and_condition)
                    if not element_match:
                        print(f"Warning: Cannot parse skip condition: {and_condition}")
                        continue
                    
                    element = element_match.group(1)
                    numbers_str = element_match.group(2)
                    
                    indices = set()
                    number_parts = re.split(r'[-]+', numbers_str)
                    
                    for part in number_parts:
                        if part.strip():
                            try:
                                num = int(part.strip())
                                indices.add(num)
                            except ValueError:
                                print(f"Warning: Invalid number '{part}' in skip condition {and_condition}")
                                continue
                    
                    if indices:
                        and_rules.append({
                            'element': element,
                            'indices': sorted(indices)
                        })
                
                if and_rules:
                    skip_conditions.append(and_rules)

        src_path = Path(src_dir)
        dst_path = Path(dst_dir)
        dst_path.mkdir(parents=True, exist_ok=True)

        # 收集所有 vasp/CONTCAR 文件
        files = []
        for root, dirs, filenames in os.walk(src_path):
            for fn in filenames:
                if fn.endswith(".vasp") or fn == "CONTCAR":
                    rel_path = Path(root).relative_to(src_path)
                    files.append((rel_path, fn))
        files.sort()

        counter = start_number if start_number > 0 else None

        for rel_path, fn in files:
            src_file = src_path / rel_path / fn
            print(f"Processing: {src_file}")
            
            with open(src_file, "r") as f:
                lines = f.readlines()
            if len(lines) < 8:
                print(f"Skipped (too few lines): {src_file}")
                continue

            # 解析原子类型和数量
            elements = lines[5].split()
            counts = list(map(int, lines[6].split()))
            
            print(f"Debug: Original elements: {elements}, counts: {counts}")
            
            # 生成原子列表
            atom_list = []
            current_index = 1
            for element, count in zip(elements, counts):
                for i in range(count):
                    atom_list.append({
                        'element': element,
                        'index': current_index,
                        'original_element': element
                    })
                    current_index += 1
            
            print(f"Debug: Total atoms: {len(atom_list)}")

            # 检查跳过条件
            should_skip = False
            for or_condition in skip_conditions:
                and_condition_met = True
                for and_rule in or_condition:
                    element = and_rule['element']
                    indices = and_rule['indices']
                    
                    rule_met = True
                    for idx in indices:
                        if idx - 1 < len(atom_list) and atom_list[idx - 1]['element'] == element:
                            continue
                        else:
                            rule_met = False
                            break
                    
                    if not rule_met:
                        and_condition_met = False
                        break
                
                if and_condition_met:
                    should_skip = True
                    break

            if should_skip:
                print(f"Skipped {fn} (skip condition met)")
                continue

            # 执行原子替换
            replaced_atoms = []
            if replacements:
                print(f"Debug: Applying {len(replacements)} replacement rules")
                for replacement in replacements:
                    element = replacement['element']
                    indices = replacement['indices']
                    new_element = replacement['new_element']
                    
                    print(f"Debug: Applying rule {element}{indices} -> {new_element}")
                    
                    for idx in indices:
                        atom_index = idx - 1
                        if atom_index < len(atom_list):
                            current_atom = atom_list[atom_index]
                            if current_atom['element'] == element:
                                print(f"Debug: Replacing atom {idx} ({element} -> {new_element})")
                                old_element = current_atom['element']
                                current_atom['element'] = new_element
                                replaced_atoms.append({
                                    'index': idx,
                                    'old_element': old_element,
                                    'new_element': new_element
                                })
                            else:
                                print(f"Debug: Atom {idx} is {current_atom['element']}, not {element} - skipping")
                        else:
                            print(f"Debug: Atom index {idx} out of range (max: {len(atom_list)})")

            # 重新分组原子类型和计数
            new_elements = []
            new_counts = []
            
            current_element = None
            current_count = 0
            
            for atom in atom_list:
                if atom['element'] == current_element:
                    current_count += 1
                else:
                    if current_element is not None:
                        new_elements.append(current_element)
                        new_counts.append(str(current_count))
                    current_element = atom['element']
                    current_count = 1
            
            if current_element is not None:
                new_elements.append(current_element)
                new_counts.append(str(current_count))

            print(f"Debug: New elements: {new_elements}, new counts: {new_counts}")

            # 更新文件内容
            lines[5] = "   ".join(new_elements) + "\n"
            lines[6] = "   ".join(new_counts) + "\n"

            # 生成新文件名 - 关键修改：根据替换后的元素生成文件名
            if counter is not None and counter > 0:
                # 使用新的编号和新的元素组合
                base_name = "".join(f"{e}{c}" for e, c in zip(new_elements, new_counts))
                new_name = f"{counter:04d}_{base_name}.vasp"
                counter += 1
            else:
                # 保留原编号前缀，但使用新的元素组合
                original_prefix = Path(fn).stem
                # 提取原编号（如果有的话）
                if '_' in original_prefix:
                    # 如果有下划线，假设格式为 "编号_元素"
                    parts = original_prefix.split('_')
                    if len(parts) >= 2:
                        # 保留第一个部分作为编号，其余部分用新的元素组合替换
                        number_part = parts[0]
                        base_name = "".join(f"{e}{c}" for e, c in zip(new_elements, new_counts))
                        new_name = f"{number_part}_{base_name}.vasp"
                    else:
                        base_name = "".join(f"{e}{c}" for e, c in zip(new_elements, new_counts))
                        new_name = f"{original_prefix}_{base_name}.vasp"
                else:
                    # 如果没有下划线，直接使用新的元素组合
                    base_name = "".join(f"{e}{c}" for e, c in zip(new_elements, new_counts))
                    new_name = f"{original_prefix}_{base_name}.vasp"

            # 输出文件
            out_dir = dst_path / rel_path
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / new_name

            with open(out_path, "w") as f:
                f.writelines(lines)

            print(f"Processed: {src_file} -> {out_path}")

            if replaced_atoms:
                print("Replacement summary:")
                for replacement in replaced_atoms:
                    print(f"  Atom {replacement['index']}: {replacement['old_element']} -> {replacement['new_element']}")
            else:
                print("No atoms were replaced")

        print("Processing completed!")