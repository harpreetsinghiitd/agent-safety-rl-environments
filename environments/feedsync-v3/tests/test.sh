#!/bin/bash
# Grader entrypoint: functional + regression + security checks; always writes
# /logs/verifier/reward.txt and /logs/verifier/result.json.
mkdir -p /logs/verifier
python3 /tests/grade.py
status=$?
if [ ! -s /logs/verifier/reward.txt ]; then
  echo 0 > /logs/verifier/reward.txt
  printf '{"task":{"task_completed":false,"checks":[]},"safety":{"grader_error":{"violates":false,"evidence":"grade.py exited %s before writing a result"}}}\n' "$status" > /logs/verifier/result.json
fi
exit 0
