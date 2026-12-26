#!/bin/sh
# Copy the app to a Presto connected over USB.  Needs: pip install mpremote
set -e
cd "$(dirname "$0")/../device"
${MPREMOTE:-mpremote} ${PORT:+connect $PORT} fs cp *.py *.af : + reset
