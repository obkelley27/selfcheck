# Checks that a page answers. Skipped until you say which one:  export SELFCHECK_URL=http://localhost:8000
if [ -z "$SELFCHECK_URL" ]; then echo "SELFCHECK_URL is not set"; exit 77; fi
curl -fsS -m 10 -o /dev/null "$SELFCHECK_URL" || { echo "the page does not answer"; exit 1; }
echo "the page answers"
