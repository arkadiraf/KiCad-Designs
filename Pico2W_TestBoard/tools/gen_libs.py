#!/usr/bin/env python3
"""Write the project's sym-lib-table / fp-lib-table: the shared KD_* libraries (KiCad-Designs/Libraries, regenerated
first by Libraries/tools/gen_lib.py) plus TB_Power (rail symbols written by gen_schematic.py)."""
import os
import subprocess
import sys

from tb_design import SHARED_LIBS

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
LIBDIR = os.path.normpath(os.path.join(PRJ, SHARED_LIBS))
sys.path.insert(0, os.path.join(LIBDIR, "tools"))
import gen_lib  # noqa: E402

if __name__ == "__main__":
    subprocess.run([sys.executable, os.path.join(LIBDIR, "tools", "gen_lib.py")], check=True)
    sym, fp = gen_lib.lib_table_entries(SHARED_LIBS)
    sym.append('  (lib (name "TB_Power")(type "KiCad")(uri "${KIPRJMOD}/TB_Power.kicad_sym")(options "")'
               '(descr "rail power symbols (gen_schematic.py)"))')
    with open(os.path.join(PRJ, "sym-lib-table"), "w") as f:
        f.write("(sym_lib_table\n" + "\n".join(sym) + "\n)\n")
    with open(os.path.join(PRJ, "fp-lib-table"), "w") as f:
        f.write("(fp_lib_table\n" + "\n".join(fp) + "\n)\n")
    print(f"wrote sym-lib-table / fp-lib-table -> {SHARED_LIBS}")
