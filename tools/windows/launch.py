"""The Windows build's entry point: PyInstaller freezes this into KaiaAscent.exe."""
import multiprocessing

from kaia_ascent.app import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
