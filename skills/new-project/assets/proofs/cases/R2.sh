#!/bin/sh
# Replays the order the broken setup prints on the shipped code: ship before the payment.
# Exit 0 only when the shipped code refuses it. Replace the command with your own test.
exec ./test/ship-before-payment.sh
