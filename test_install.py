"""
Installation verification script

Run this script to verify that all dependencies are installed correctly.
"""

import sys
import importlib

def check_package(package_name, import_name=None):
    """Check if a package is installed"""
    if import_name is None:
        import_name = package_name
    try:
        importlib.import_module(import_name)
        print(f"  [OK] {package_name}")
        return True
    except ImportError:
        print(f"  [FAIL] {package_name} - Not installed")
        return False

def main():
    print("=" * 50)
    print("Stock Monitor System - Installation Check")
    print("=" * 50)
    print()

    # Check Python version
    print(f"Python version: {sys.version}")
    if sys.version_info < (3, 9):
        print("  [WARNING] Python 3.9+ is recommended")
    print()

    # Check required packages
    print("Checking required packages:")
    packages = [
        ("finnhub-python", "finnhub"),
        ("yfinance", "yfinance"),
        ("pandas", "pandas"),
        ("numpy", "numpy"),
        ("python-dotenv", "dotenv"),
        ("pyyaml", "yaml"),
        ("schedule", "schedule"),
        ("requests", "requests"),
        ("websocket-client", "websocket"),
        ("PyQt6", "PyQt6"),
        ("win10toast-click", "win10toast_click"),
        ("plyer", "plyer"),
        ("loguru", "loguru"),
    ]

    results = []
    for package_name, import_name in packages:
        results.append(check_package(package_name, import_name))

    print()

    # Check project modules
    print("Checking project modules:")
    try:
        from src.utils.config import load_config
        print("  [OK] Config module")
    except Exception as e:
        print(f"  [FAIL] Config module: {e}")

    try:
        from src.data.collector import DataManager
        print("  [OK] Data collector module")
    except Exception as e:
        print(f"  [FAIL] Data collector module: {e}")

    try:
        from src.strategy.engine import StrategyEngine
        print("  [OK] Strategy engine module")
    except Exception as e:
        print(f"  [FAIL] Strategy engine module: {e}")

    try:
        from src.notification.notifier import NotificationManager
        print("  [OK] Notification module")
    except Exception as e:
        print(f"  [FAIL] Notification module: {e}")

    try:
        from src.gui.main_window import MainWindow
        print("  [OK] GUI module")
    except Exception as e:
        print(f"  [FAIL] GUI module: {e}")

    print()

    # Summary
    passed = sum(results)
    total = len(results)
    print(f"Summary: {passed}/{total} packages installed")

    if passed == total:
        print()
        print("All checks passed! You can run the application with:")
        print("  python main.py")
    else:
        print()
        print("Some packages are missing. Install them with:")
        print("  pip install -r requirements.txt")

    print()
    print("=" * 50)

if __name__ == "__main__":
    main()
