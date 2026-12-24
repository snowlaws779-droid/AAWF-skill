"""Forward older commands to the single source reader."""

if __name__ == "__main__":
    import sys

    if not (sys.flags.isolated and sys.flags.no_site):
        sys.exit("Use python -I -S with the installed reader.")
    from pathlib import Path
    from runpy import run_path

    run_path(str(Path(__file__).with_name("aawf.py")), run_name="__main__")
