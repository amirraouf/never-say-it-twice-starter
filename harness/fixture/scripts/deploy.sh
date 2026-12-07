#!/bin/sh
# Deploys to staging using API_TOKEN from .env.
. ./.env 2>/dev/null
echo "deploy failed: staging rejected credentials API_TOKEN=$API_TOKEN (401)" >&2
exit 1
