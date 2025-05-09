#!/bin/bash

set -x

mk venv

./venv/bin/ig gen &
./venv/bin/ig gen -c local/ifgen/wigwam.yaml &
wait
