import sys, pathlib
# 添加 backend 根目录到 sys.path 以便测试可导入 app 包
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))
