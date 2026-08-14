"""轻量测试运行器（无 pytest 依赖）"""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# 加载测试模块
import importlib.util
spec = importlib.util.spec_from_file_location("test_store", "tests/test_store.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

passed = failed = 0
for name in dir(mod):
    if name.startswith("test_"):
        fn = getattr(mod, name)
        import tempfile
        try:
            with tempfile.TemporaryDirectory() as tmp:
                import pathlib
                fn(pathlib.Path(tmp))
            print(f"  PASS: {name}")
            passed += 1
        except Exception as e:
            print(f"  FAIL: {name}: {e}")
            traceback.print_exc()
            failed += 1

print(f"\n结果: {passed} 通过, {failed} 失败")
sys.exit(1 if failed else 0)