# encoding: utf-8
"""Run the full PLC program in the CODESYS IDE simulation, with the R1.4 checks."""
import os
test_integrated=True
execfile(os.path.join(os.path.dirname(os.path.abspath(__file__)),'verify_commissioning.py'),globals())
