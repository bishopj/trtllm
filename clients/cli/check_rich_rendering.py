#!/usr/bin/env python3
"""
check_rich_rendering.py

Diagnostic script to check and verify Rich/pretty-print rendering configuration.
Helps troubleshoot if pretty-print/Rich output is not displaying.

Usage:
    python3 check_rich_rendering.py          # Check status
    python3 check_rich_rendering.py --fix    # Attempt to fix issues
    python3 check_rich_rendering.py --test   # Run rendering tests
"""

import sys
import os
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent))


def check_environment():
    """Check environment variables."""
    print("ENVIRONMENT VARIABLES:")
    print("-" * 60)
    
    env_vars = {
        "TRTLLM_USE_RICH": os.getenv("TRTLLM_USE_RICH", "not set"),
        "TERM": os.getenv("TERM", "not set"),
        "COLORTERM": os.getenv("COLORTERM", "not set"),
        "NO_COLOR": os.getenv("NO_COLOR", "not set"),
    }
    
    for key, value in env_vars.items():
        status = "✓" if value not in ("", "0", "false", "no") else "✗"
        print(f"  {status} {key}: {value}")
    
    return env_vars


def check_modules():
    """Check if Rich-related modules can be imported."""
    print("\nMODULE AVAILABILITY:")
    print("-" * 60)
    
    try:
        import rich
        from importlib.metadata import version
        try:
            rich_version = version("rich")
            print(f"  ✓ rich: {rich_version}")
        except:
            print("  ✓ rich: Loaded (version unknown)")
    except ImportError:
        print("  ✗ rich: NOT INSTALLED")
        return False
    
    try:
        from rich_renderer import render_response_rich, render_dispatched_response_rich
        print("  ✓ rich_renderer: Loaded")
    except ImportError as e:
        print(f"  ✗ rich_renderer: {e}")
        return False
    
    try:
        from rich_tool_display import show_tool_call_request_rich
        print("  ✓ rich_tool_display: Loaded")
    except ImportError as e:
        print(f"  ✗ rich_tool_display: {e}")
        return False
    
    return True


def check_config():
    """Check configuration."""
    print("\nCONFIGURATION STATE:")
    print("-" * 60)
    
    from config import Config
    cfg = Config()
    
    print(f"  use_rich: {cfg.use_rich}")
    if cfg.use_rich:
        print("    ✓ Rich rendering is ENABLED in config")
    else:
        print("    ✗ Rich rendering is DISABLED in config")
    
    return cfg


def check_rendering():
    """Check if rendering actually works."""
    print("\nRENDERING CAPABILITY:")
    print("-" * 60)
    
    try:
        from trtllm_client import RICH_AVAILABLE
        from config import Config
        from response_handler import LLMResponse
        from trtllm_client import dispatch_response
        
        cfg = Config()
        
        print(f"  RICH_AVAILABLE: {RICH_AVAILABLE}")
        print(f"  cfg.use_rich: {cfg.use_rich}")
        print(f"  Should render with Rich: {cfg.use_rich and RICH_AVAILABLE}")
        
        if cfg.use_rich and RICH_AVAILABLE:
            # Try to render a sample response
            response = LLMResponse(
                content="**Rich rendering test** - If you see decorative boxes above "
                        "and below this text, Rich rendering is working correctly.",
                finish_reason="stop",
                tool_calls=None,
                raw_response={}
            )
            
            dispatched = dispatch_response(response)
            
            from rich_renderer import render_dispatched_response_rich
            print("\n  RENDERING TEST OUTPUT:")
            print("  " + "-" * 56)
            render_dispatched_response_rich(dispatched)
            print("  " + "-" * 56)
            return True
        else:
            print("\n  ✗ Rich rendering is not available or disabled")
            return False
    except Exception as e:
        print(f"\n  ✗ Error during rendering test: {e}")
        import traceback
        traceback.print_exc()
        return False


def fix_issues():
    """Attempt to fix known issues."""
    print("\nATTEMPTING FIXES:")
    print("-" * 60)
    
    # Check environment
    env_vars = check_environment()
    
    issues = []
    if env_vars["TRTLLM_USE_RICH"] == "false":
        issues.append(
            "TRTLLM_USE_RICH is set to 'false'. To enable Rich:\n"
            "  Unset: unset TRTLLM_USE_RICH\n"
            "  Or run CLI with: TRTLLM_USE_RICH=true python3 trtllm_client.py"
        )
    
    if env_vars["NO_COLOR"]:
        issues.append(
            "NO_COLOR environment variable is set, which disables color output.\n"
            "  To enable colors: unset NO_COLOR"
        )
    
    if env_vars["TERM"] == "not set":
        issues.append(
            "TERM is not set. Rich formatting may not work properly.\n"
            "  Try: export TERM=xterm-256color"
        )
    
    if issues:
        print("\nIdentified issues:")
        for i, issue in enumerate(issues, 1):
            print(f"\n  {i}. {issue}")
        return False
    else:
        print("  ✓ No issues found")
        return True


def main():
    """Main diagnostic routine."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Check and troubleshoot Rich rendering in TRT-LLM CLI"
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Attempt to fix identified issues"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Run rendering tests"
    )
    
    args = parser.parse_args()
    
    print("\n" + "=" * 60)
    print("RICH RENDERING DIAGNOSTIC")
    print("=" * 60 + "\n")
    
    # Always check environment and modules first
    env_vars = check_environment()
    modules_ok = check_modules()
    cfg = check_config()
    
    if args.fix:
        fix_ok = fix_issues()
        if fix_ok:
            print("\n✓ No issues found")
        else:
            print("\nPlease address the issues listed above and try again.")
    
    if args.test:
        rendering_ok = check_rendering()
        if rendering_ok:
            print("\n✓ Rich rendering is working correctly!")
        else:
            print("\n✗ Rich rendering is not working. See issues above.")
    
    if not (args.fix or args.test):
        # Default: just show status
        print("\nSTATUS SUMMARY:")
        print("-" * 60)
        print(f"  ✓ Modules available: {modules_ok}")
        print(f"  ✓ Rich enabled in config: {cfg.use_rich}")
        
        try:
            from trtllm_client import RICH_AVAILABLE
            print(f"  ✓ Rich library loaded: {RICH_AVAILABLE}")
        except:
            print("  ✗ Rich library not available")
        
        print("\nTo enable Rich/pretty-print in the CLI:")
        print("  1. Run: //pp on     (in the CLI)")
        print("  2. Or: TRTLLM_USE_RICH=true python3 trtllm_client.py")
        print("\nTo check for issues:")
        print("  python3 check_rich_rendering.py --fix")
        print("\nTo run rendering test:")
        print("  python3 check_rich_rendering.py --test")
    
    print("\n" + "=" * 60 + "\n")


if __name__ == "__main__":
    main()
