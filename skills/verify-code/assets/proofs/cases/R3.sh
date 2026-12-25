#!/bin/sh
# Use: drives the running app the way a person does and checks what it does.
# Exit 0 only when the rule held. Save what you saw under "$VERIFY_EVIDENCE":
# the check refuses a run that leaves nothing there.
# Replace the commands with your app's own.
set -eu
ask() {
  answer=$(./bin/shop refund --paid 1000 --ask "$1" 2>&1) && accepted=yes || accepted=no
  printf 'asked %s of 1000, accepted: %s\n%s\n' "$1" "$accepted" "$answer" >>"$VERIFY_EVIDENCE/refund.txt"
}
# An app that fails at everything refuses nothing: first see it do what is allowed.
ask 1000; [ "$accepted" = yes ]
ask 1001; [ "$accepted" = no ]
