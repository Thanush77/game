#!/bin/zsh
set -eu
cd -- "${0:A:h}"
if ! command -v npm >/dev/null 2>&1; then
  print 'Node/npm is not available in this terminal. Open a terminal with Node18+ configured.'
  read -r '?Press Return to close. '
  exit 1
fi
print 'Enter the Serverless CLI token from your own BotFather test bot in the masked local prompt.'
print 'This links access and runs a read-only preflight. It does not deploy or run the remote module.'
npm run login
npm run probe
print 'Access linked. Return to Codex to continue the Telegram runtime test.'
read -r '?Press Return to close. '
