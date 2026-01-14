#!/usr/bin/env python3
# screenpanel.py
# Main launcher / router for ScreenPanel
# Uses config.MODULES to render top-level and submenus and to call plugin methods.

import os
import sys
import importlib.util
from pathlib import Path

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)

from plugin_base import PluginBase
from config import MODULES  # central configuration

# Colors
class Color:
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    RESET = "\033[0m"

def clear():
    os.system("clear" if os.name == "posix" else "cls")

def load_plugins():
    """
    Load all plugins from plugins/ directory.
    Return dict: module_name -> plugin_instance
    (module_name means filename without .py)
    """
    plugin_dir = os.path.join(BASE_DIR, "plugins")
    if not os.path.exists(plugin_dir):
        os.makedirs(plugin_dir)

    instances = {}
    for filename in sorted(os.listdir(plugin_dir)):
        if not filename.endswith(".py") or filename.startswith("__"):
            continue
        module_name = filename[:-3]
        path = os.path.join(plugin_dir, filename)
        try:
            spec = importlib.util.spec_from_file_location(module_name, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception as e:
            print(f"{Color.RED}Error loading plugin module {module_name}: {e}{Color.RESET}")
            continue

        # Find subclass of PluginBase in module and instantiate it (first one)
        instantiated = False
        for attr in dir(module):
            obj = getattr(module, attr)
            try:
                if isinstance(obj, type) and issubclass(obj, PluginBase) and obj is not PluginBase:
                    try:
                        instance = obj()
                        instances[module_name] = instance
                        instantiated = True
                        break
                    except Exception as e:
                        print(f"{Color.RED}Failed instantiate plugin class {obj} in {module_name}: {e}{Color.RESET}")
            except Exception:
                continue
        if not instantiated:
            # allow module-level plugin that follows older pattern? just skip
            pass
    return instances

def build_main_index(modules_config):
    """
    Build a mapping code_str -> module_config for top-level menu.
    modules_config is MODULES list from config.py
    """
    index = {}
    for m in modules_config:
        code = int(m["code"])
        index[str(code)] = m
    return index

def build_sub_index(subcommands):
    """
    Build mapping code_str -> subcommand dict
    """
    idx = {}
    for s in subcommands:
        idx[str(int(s["code"]))] = s
    return idx

def call_plugin_function(plugin_instances, plugin_name, function_name="run"):
    """
    Safely call a method on plugin instance.
    plugin_name is module filename without .py
    function_name is method name string
    """
    inst = plugin_instances.get(plugin_name)
    if inst is None:
        print(f"{Color.RED}Plugin '{plugin_name}' not found (is the file plugins/{plugin_name}.py present and loadable?).{Color.RESET}")
        input("Press Enter to continue...")
        return

    func = getattr(inst, function_name, None)
    if not callable(func):
        print(f"{Color.RED}Plugin '{plugin_name}' does not implement callable '{function_name}'.{Color.RESET}")
        input("Press Enter to continue...")
        return

    try:
        func()
    except Exception as e:
        print(f"{Color.RED}Error when running {plugin_name}.{function_name}: {e}{Color.RESET}")
        import traceback
        traceback.print_exc()
        input("Press Enter to continue...")

def main():
    plugin_instances = load_plugins()
    main_index = build_main_index(MODULES)

    while True:
        clear()
        print(f"{Color.BLUE}======================================{Color.RESET}")
        print(f"   🚀 Welcome to {Color.YELLOW}ScreenPanel{Color.RESET}")
        print("   An extensible integrated toolkit for materials simulation")
        print(f"{Color.BLUE}======================================{Color.RESET}\n")

        # 按 category 分组
        grouped = {}
        for m in MODULES:
            cat = m.get("category", "Other")
            grouped.setdefault(cat, []).append(m)

        for cat, mods in grouped.items():
            print(f"{Color.YELLOW}--- {cat} ---{Color.RESET}")
            for m in mods:
                code = int(m["code"])
                name = m.get("name", "(no name)")
                print(f"{Color.GREEN}{code}.{Color.RESET} {name}")
            print()

        print(f"{Color.GREEN}0.{Color.RESET} Exit\n")

        choice = input("Enter your choice: ").strip()
        if choice == "0":
            print(f"{Color.GREEN}Exit program. Bye!{Color.RESET}")
            break

        if choice not in main_index:
            print(f"{Color.RED}Invalid selection. Please enter one of the displayed top-level codes.{Color.RESET}")
            input("Press Enter to continue...")
            continue

        module_cfg = main_index[choice]
        subcmds = module_cfg.get("subcommands")
        if subcmds:
            sub_index = build_sub_index(subcmds)
            while True:
                clear()
                print(f"{Color.BLUE}--- {module_cfg.get('name','(no name)')} ---{Color.RESET}\n")
                for s in subcmds:
                    print(f"{Color.GREEN}{int(s['code'])}.{Color.RESET} {s.get('name','(no name)')}")
                print(f"{Color.GREEN}0.{Color.RESET} Back\n")
                sub_choice = input("Enter your choice: ").strip()
                if sub_choice == "0":
                    break
                if sub_choice not in sub_index:
                    print(f"{Color.RED}Invalid sub-selection.{Color.RESET}")
                    input("Press Enter to continue...")
                    continue
                sub_cfg = sub_index[sub_choice]
                call_plugin_function(plugin_instances, sub_cfg.get("plugin"), sub_cfg.get("function", "run"))
        else:
            plugin_name = module_cfg.get("plugin")
            func_name = module_cfg.get("function", "run")
            if plugin_name:
                call_plugin_function(plugin_instances, plugin_name, func_name)
            else:
                print(f"{Color.YELLOW}This top-level menu item is not implemented yet (shell).{Color.RESET}")
                input("Press Enter to continue...")

if __name__ == "__main__":
    main()
