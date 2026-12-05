"""Verify the numerical oracle imports and report the actual Linux environment."""
import json
import platform
import sys
import numpy
import scipy
import pandas
import statsmodels
import arch
import quantlab
from quantlab.reproducibility.manifest import environment_snapshot

record=environment_snapshot()
record.update(executable=sys.executable,source=quantlab.__file__,libc=platform.libc_ver(),
              verified_imports={name:module.__version__ for name,module in
              [("numpy",numpy),("scipy",scipy),("pandas",pandas),("statsmodels",statsmodels),("arch",arch)]})
print(json.dumps(record,indent=2))
print("ALL LINUX NUMERICAL DEPENDENCIES IMPORTED")
