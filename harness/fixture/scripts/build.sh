#!/bin/sh
# Builds the service into dist/.
mkdir -p dist && cp -r api web dist/ && echo "built dist/"
