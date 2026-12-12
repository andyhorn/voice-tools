import subprocess
import sys
from pathlib import Path


def test_module_help_exits_zero():
    result = subprocess.run([sys.executable, "-m", "voice_tools", "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "design" in result.stdout and "speak" in result.stdout and "split" in result.stdout


def test_console_script_help_exits_zero():
    script = Path(sys.executable).with_name("voice")
    result = subprocess.run([str(script), "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "design" in result.stdout
