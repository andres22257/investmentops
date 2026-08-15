"""Test earnings-screener with OpenRouter configuration."""
import subprocess
import sys

def test_earnings_screener():
    """Test earnings-screener command with OpenRouter."""
    cmd = [
        sys.executable, "-m", "investmentops",
        "earnings-screener",
        "--num-candidates", "3",
        "--days", "30"
    ]
    
    print("Testing earnings-screener with OpenRouter...")
    print(f"Command: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 minutes
        )
        
        print(f"Exit code: {result.returncode}")
        print(f"STDOUT:\n{result.stdout}")
        if result.stderr:
            print(f"STDERR:\n{result.stderr}")
        
        if result.returncode == 0:
            print("earnings-screener with OpenRouter: SUCCESS")
            return True
        else:
            print("earnings-screener with OpenRouter: FAILED")
            return False
    except subprocess.TimeoutExpired:
        print("earnings-screener with OpenRouter: TIMEOUT")
        return False
    except Exception as e:
        print(f"earnings-screener with OpenRouter: ERROR - {e}")
        return False

if __name__ == "__main__":
    success = test_earnings_screener()
    sys.exit(0 if success else 1)