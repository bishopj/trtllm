#!/usr/bin/env python3

import sys
import yaml

cfg = yaml.safe_load(open(sys.argv[1]))

path = sys.argv[2]

value = cfg

for part in path.split("."):
    value = value[part]

print(value)
