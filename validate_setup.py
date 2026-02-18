#!/usr/bin/env python
"""
validate_setup.py — Pre-flight checks before running main.py

Validates:
  1. All dependencies are installed
  2. Config paths exist
  3. Chrome profile is valid
  4. Gemini URLs are accessible
  5. Database is initialized
"""

import sys
from pathlib import Path

def check_imports():
    """Verify all required packages are installed."""
    print("\n[1] Checking imports...")
    packages = {
        "selenium": "Selenium (browser automation)",
        "undetected_chromedriver": "Undetected ChromeDriver (stealth)",
        "moviepy": "MoviePy (video assembly)",
        "kokoro_onnx": "Kokoro ONNX (TTS)",
        "soundfile": "SoundFile (audio I/O)",
        "scipy": "SciPy (signal processing)",
        "sqlalchemy": "SQLAlchemy (ORM)",
        "rich": "Rich (CLI formatting)",
        "requests": "Requests (HTTP)",
        "PIL": "Pillow (image processing)",
    }

    missing = []
    for pkg, name in packages.items():
        try:
            __import__(pkg)
            print(f"  ✓ {name}")
        except ImportError:
            print(f"  ✗ {name} — MISSING")
            missing.append(pkg)

    if missing:
        print(f"\n⚠️  Missing packages: {', '.join(missing)}")
        print(f"   Run: pip install {' '.join(missing)}")
        return False
    return True


def check_paths():
    """Verify config paths exist or can be created."""
    print("\n[2] Checking paths...")
    import config

    paths = {
        "OUTPUT_DIR": config.OUTPUT_DIR,
        "ASSETS_DIR": config.ASSETS_DIR,
        "TEMP_DIR": config.TEMP_DIR,
        "LOGS_DIR": config.LOGS_DIR,
    }

    for name, path in paths.items():
        if path.exists():
            print(f"  ✓ {name}: {path}")
        else:
            try:
                path.mkdir(parents=True, exist_ok=True)
                print(f"  ✓ {name}: {path} (created)")
            except Exception as e:
                print(f"  ✗ {name}: {e}")
                return False
    return True


def check_chrome_profile():
    """Verify Chrome profile directory."""
    print("\n[3] Checking Chrome profile...")
    import config

    profile_dir = Path(config.CHROME_PROFILE_DIR)
    if profile_dir.exists():
        print(f"  ✓ Profile exists: {profile_dir}")
        # Check for Local State file (marker of valid profile)
        local_state = profile_dir / "Local State"
        if local_state.exists():
            print(f"  ✓ Valid Chrome profile detected")
            return True
        else:
            print(f"  ⚠️  Local State not found — profile may be empty")
            print(f"     Run Chrome once to initialize: chrome --user-data-dir={profile_dir}")
            return False
    else:
        print(f"  ✗ Profile directory missing: {profile_dir}")
        print(f"     Create with: chrome --user-data-dir={profile_dir}")
        return False


def check_database():
    """Initialize database."""
    print("\n[4] Checking database...")
    try:
        from database import init_db, get_session
        init_db()
        session = get_session()
        session.close()
        print(f"  ✓ Database initialized")
        return True
    except Exception as e:
        print(f"  ✗ Database error: {e}")
        return False


def check_urls():
    """Validate Gemini URLs are accessible."""
    print("\n[5] Checking Gemini URLs...")
    import config
    import requests

    urls = {
        "SCRIPT_CHAT_URL": config.SCRIPT_CHAT_URL,
        "IMAGE_CHAT_URL": config.IMAGE_CHAT_URL,
    }

    for name, url in urls.items():
        try:
            resp = requests.head(url, timeout=5, allow_redirects=True)
            if resp.status_code < 400:
                print(f"  ✓ {name}: accessible")
            else:
                print(f"  ⚠️  {name}: returned {resp.status_code}")
        except Exception as e:
            print(f"  ✗ {name}: {e}")
            print(f"     Make sure you're logged into Gemini")
            return False
    return True


def main():
    print("=" * 70)
    print("YTAutomation — Setup Validation")
    print("=" * 70)

    checks = [
        ("Imports", check_imports),
        ("Paths", check_paths),
        ("Chrome Profile", check_chrome_profile),
        ("Database", check_database),
        ("Gemini URLs", check_urls),
    ]

    results = []
    for name, func in checks:
        try:
            result = func()
            results.append((name, result))
        except Exception as e:
            print(f"\n✗ {name}: {e}")
            results.append((name, False))

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    for name, result in results:
        status = "✓" if result else "✗"
        print(f"  {status} {name}")

    all_pass = all(r for _, r in results)
    print("=" * 70)

    if all_pass:
        print("\n✅ All checks passed! You're ready to run:")
        print("\n  python main.py\n")
        return 0
    else:
        print("\n❌ Some checks failed. Please follow the recommendations above.")
        print("    Then run this script again to re-validate.\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
