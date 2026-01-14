from prompt_toolkit import prompt
from prompt_toolkit.completion import PathCompleter

def input_path(message="Enter path: "):
        """
        Input a path with Tab completion support.
        """
        completer = PathCompleter(expanduser=True)
        return prompt(message, completer=completer)


def input_text(message="Enter text: "):
        """
        Input normal text (still supports history & editing).
        """
        return prompt(message)

class PluginBase:
    """所有插件都应该继承这个基类"""

    name = "Unnamed Plugin"       # 插件名
    category = "基本流程"           # 插件分类，默认放到基本流程里

    def run(self):
        """插件的主要逻辑"""
        raise NotImplementedError("插件必须实现 run() 方法")