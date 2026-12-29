#!/bin/sh
# Plays on the shipped script the order in which SavedProofs.tla breaks without each of its four steps: a proof edited
# while it runs, a tool updated while a proof runs, a check stopped while it saves, and another clone with the same
# files. tests/test_saved_proofs.py also changes each file, tool and setting, and damages each saved file.
# Here proofs.sh judges other projects, so the plan it judges this one by would be the wrong one.
unset NEW_PROJECT_PLAN NEW_PROJECT_FRESH
pass=test_saved_proofs.OnlyAWholePassIsSaved
cd tests && exec python3 -m unittest $pass.test_a_proof_edited_while_it_runs $pass.test_a_tool_updated_while_a_proof_runs \
  $pass.test_a_check_stopped_while_it_saves \
  test_saved_proofs.ReusedOnlyWhenNothingChanged.test_another_project_with_the_same_files_runs_its_proofs
